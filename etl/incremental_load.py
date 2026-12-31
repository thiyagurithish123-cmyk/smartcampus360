import psycopg2
import pandas as pd

from datetime import timedelta
from psycopg2.extras import Json


# --------------------------------------------------
# 1. DATE KEY
# --------------------------------------------------

def get_date_key(date_value):

    return int(
        pd.Timestamp(date_value).strftime("%Y%m%d")
    )


# --------------------------------------------------
# 2. LOAD DATE DIMENSION
# --------------------------------------------------

def load_dim_dates(cursor, data):

    dates = set()

    for name in ["energy", "occupancy"]:

        if not data[name].empty:

            dates.update(
                data[name]["reading_date"].tolist()
            )

    if not data["equipment"].empty:

        dates.update(
            data["equipment"]["purchase_date"].tolist()
        )

    if not data["maintenance"].empty:

        dates.update(
            data["maintenance"]["maintenance_date"].tolist()
        )

    for date_value in dates:

        date_value = pd.Timestamp(date_value).date()

        cursor.execute(
            """
            INSERT INTO dw.dim_date (
                date_key,
                full_date,
                day,
                month,
                month_name,
                quarter,
                year,
                day_name
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (full_date) DO NOTHING;
            """,
            (
                get_date_key(date_value),
                date_value,
                date_value.day,
                date_value.month,
                date_value.strftime("%B"),
                (date_value.month - 1) // 3 + 1,
                date_value.year,
                date_value.strftime("%A")
            )
        )


# --------------------------------------------------
# 3. LOAD BUILDING DIMENSION
# --------------------------------------------------

def load_dim_buildings(cursor, df):

    if df.empty:
        return

    buildings = df[["building_id"]].drop_duplicates()

    for _, row in buildings.iterrows():

        building_id = str(row["building_id"]).strip()

        cursor.execute(
            """
            INSERT INTO dw.dim_building (
                building_id,
                building_name
            )
            VALUES (%s, %s)
            ON CONFLICT (building_id) DO NOTHING;
            """,
            (
                building_id,
                f"Building {building_id}"
            )
        )


# --------------------------------------------------
# 4. LOAD ROOM DIMENSION
# --------------------------------------------------

def load_dim_rooms(cursor, energy_df, occupancy_df):

    if energy_df.empty and occupancy_df.empty:
        return

    room_data = {}

    if not energy_df.empty:

        for _, row in energy_df.iterrows():

            room_id = str(row["room_id"]).strip()
            building_id = str(row["building_id"]).strip()

            if room_id in room_data:

                if room_data[room_id]["building_id"] != building_id:

                    raise ValueError(
                        f"Room {room_id} belongs to multiple buildings."
                    )

            else:

                room_data[room_id] = {
                    "building_id": building_id,
                    "room_type": None,
                    "capacity": None
                }

    if not occupancy_df.empty:

        for _, row in occupancy_df.iterrows():

            room_id = str(row["room_id"]).strip()

            if room_id not in room_data:
                continue

            existing_type = room_data[room_id]["room_type"]

            if (
                existing_type is not None
                and existing_type != row["room_type"]
            ):

                raise ValueError(
                    f"Inconsistent room type for {room_id}."
                )

            room_data[room_id]["room_type"] = row["room_type"]

            room_data[room_id]["capacity"] = int(
                row["total_capacity"]
            )

    for room_id, details in room_data.items():

        cursor.execute(
            """
            SELECT building_key
            FROM dw.dim_building
            WHERE building_id = %s;
            """,
            (details["building_id"],)
        )

        building_result = cursor.fetchone()

        if building_result is None:

            raise ValueError(
                f"Building {details['building_id']} not found."
            )

        building_key = building_result[0]

        cursor.execute(
            """
            INSERT INTO dw.dim_room (
                room_id,
                building_key,
                room_type,
                total_capacity
            )
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (room_id) DO NOTHING;
            """,
            (
                room_id,
                building_key,
                details["room_type"],
                details["capacity"]
            )
        )


# --------------------------------------------------
# 5. LOAD EQUIPMENT DIMENSION - SCD TYPE 2
# --------------------------------------------------

def load_dim_equipment(cursor, df):

    if df.empty:
        return

    df = df.sort_values(
        "loaded_at",
        kind="stable"
    )

    df = df.drop_duplicates(
        subset=["equipment_id"],
        keep="last"
    )

    for _, row in df.iterrows():

        equipment_id = str(row["equipment_id"]).strip()
        room_id = str(row["room_id"]).strip()

        cursor.execute(
            """
            SELECT room_key
            FROM dw.dim_room
            WHERE room_id = %s;
            """,
            (room_id,)
        )

        room_result = cursor.fetchone()

        if room_result is None:

            raise ValueError(
                f"Room {room_id} not found for equipment {equipment_id}."
            )

        room_key = room_result[0]

        equipment_type = row["equipment_type"]
        asset_tag = row["asset_tag"]
        equipment_status = row["equipment_status"]

        purchase_date = pd.Timestamp(
            row["purchase_date"]
        ).date()

        rated_power_kw = float(
            row["rated_power_kw"]
        )

        cursor.execute(
            """
            SELECT
                equipment_key,
                room_key,
                equipment_type,
                asset_tag,
                equipment_status,
                purchase_date,
                rated_power_kw,
                valid_from
            FROM dw.dim_equipment
            WHERE equipment_id = %s
              AND is_current = TRUE;
            """,
            (equipment_id,)
        )

        existing = cursor.fetchone()

        if existing is None:

            cursor.execute(
                """
                INSERT INTO dw.dim_equipment (
                    equipment_id,
                    room_key,
                    equipment_type,
                    asset_tag,
                    equipment_status,
                    purchase_date,
                    rated_power_kw,
                    valid_from,
                    valid_to,
                    is_current
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, NULL, TRUE
                );
                """,
                (
                    equipment_id,
                    room_key,
                    equipment_type,
                    asset_tag,
                    equipment_status,
                    purchase_date,
                    rated_power_kw,
                    purchase_date
                )
            )

            print(
                f"NEW equipment inserted: {equipment_id}"
            )

            continue

        (
            equipment_key,
            old_room_key,
            old_equipment_type,
            old_asset_tag,
            old_equipment_status,
            old_purchase_date,
            old_rated_power_kw,
            old_valid_from
        ) = existing

        changed = (
            old_room_key != room_key
            or old_equipment_type != equipment_type
            or old_asset_tag != asset_tag
            or old_equipment_status != equipment_status
            or old_purchase_date != purchase_date
            or float(old_rated_power_kw) != rated_power_kw
        )

        if not changed:

            print(
                f"NO CHANGE: {equipment_id}"
            )

            continue

        change_date = pd.Timestamp(
            row["loaded_at"]
        ).date()

        if change_date <= old_valid_from:

            raise ValueError(
                f"Invalid SCD date for {equipment_id}. "
                "Change date must be later than current valid_from."
            )

        old_valid_to = change_date - timedelta(days=1)

        cursor.execute(
            """
            UPDATE dw.dim_equipment
            SET
                valid_to = %s,
                is_current = FALSE
            WHERE equipment_key = %s;
            """,
            (
                old_valid_to,
                equipment_key
            )
        )

        cursor.execute(
            """
            INSERT INTO dw.dim_equipment (
                equipment_id,
                room_key,
                equipment_type,
                asset_tag,
                equipment_status,
                purchase_date,
                rated_power_kw,
                valid_from,
                valid_to,
                is_current
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, NULL, TRUE
            );
            """,
            (
                equipment_id,
                room_key,
                equipment_type,
                asset_tag,
                equipment_status,
                purchase_date,
                rated_power_kw,
                change_date
            )
        )

        print(
            f"SCD TYPE 2 UPDATED: {equipment_id}"
        )


# --------------------------------------------------
# 6. LOAD ENERGY FACT TABLE - UPSERT
# --------------------------------------------------

def load_fact_energy(cursor, df):

    if df.empty:
        return

    for _, row in df.iterrows():

        date_key = get_date_key(
            row["reading_date"]
        )

        cursor.execute(
            """
            SELECT
                b.building_key,
                r.room_key
            FROM dw.dim_building b
            JOIN dw.dim_room r
              ON r.building_key = b.building_key
            WHERE b.building_id = %s
              AND r.room_id = %s;
            """,
            (
                row["building_id"],
                row["room_id"]
            )
        )

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Dimension lookup failed for energy record "
                f"{row['building_id']} / {row['room_id']}."
            )

        building_key, room_key = result

        cursor.execute(
            """
            INSERT INTO dw.fact_energy (
                date_key,
                building_key,
                room_key,
                energy_kwh,
                rate_per_kwh,
                energy_cost
            )
            VALUES (%s, %s, %s, %s, %s, %s)

            ON CONFLICT (date_key, room_key)
            DO UPDATE SET
                building_key = EXCLUDED.building_key,
                energy_kwh = EXCLUDED.energy_kwh,
                rate_per_kwh = EXCLUDED.rate_per_kwh,
                energy_cost = EXCLUDED.energy_cost;
            """,
            (
                date_key,
                building_key,
                room_key,
                float(row["energy_kwh"]),
                float(row["rate_per_kwh"]),
                float(row["energy_cost"])
            )
        )

        print(
            f"ENERGY UPSERT: {row['building_id']} / "
            f"{row['room_id']} / {row['reading_date']}"
        )


# --------------------------------------------------
# 7. LOAD OCCUPANCY FACT TABLE
# --------------------------------------------------

def load_fact_occupancy(cursor, df):

    if df.empty:
        return

    for _, row in df.iterrows():

        date_key = get_date_key(
            row["reading_date"]
        )

        cursor.execute(
            """
            SELECT room_key
            FROM dw.dim_room
            WHERE room_id = %s;
            """,
            (row["room_id"],)
        )

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Room {row['room_id']} not found for occupancy."
            )

        room_key = result[0]

        cursor.execute(
            """
            INSERT INTO dw.fact_occupancy (
                date_key,
                room_key,
                occupied_count,
                operating_hours
            )
            SELECT %s, %s, %s, %s
            WHERE NOT EXISTS (
                SELECT 1
                FROM dw.fact_occupancy
                WHERE date_key = %s
                  AND room_key = %s
            );
            """,
            (
                date_key,
                room_key,
                int(row["occupied_count"]),
                float(row["operating_hours"]),
                date_key,
                room_key
            )
        )


# --------------------------------------------------
# 8. LOAD MAINTENANCE FACT TABLE
# --------------------------------------------------

def load_fact_maintenance(cursor, df):

    if df.empty:
        return

    for _, row in df.iterrows():

        maintenance_date = pd.Timestamp(
            row["maintenance_date"]
        ).date()

        date_key = get_date_key(
            maintenance_date
        )

        cursor.execute(
            """
            SELECT equipment_key
            FROM dw.dim_equipment
            WHERE equipment_id = %s
              AND valid_from <= %s
              AND (
                    valid_to IS NULL
                    OR valid_to >= %s
              )
            ORDER BY valid_from DESC
            LIMIT 1;
            """,
            (
                row["equipment_id"],
                maintenance_date,
                maintenance_date
            )
        )

        equipment_result = cursor.fetchone()

        if equipment_result is None:

            raise ValueError(
                f"No equipment version found for "
                f"{row['equipment_id']} on {maintenance_date}."
            )

        equipment_key = equipment_result[0]

        cursor.execute(
            """
            INSERT INTO dw.fact_maintenance (
                maintenance_id,
                equipment_key,
                date_key,
                issue_description,
                maintenance_status,
                maintenance_cost,
                performed_by
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (maintenance_id) DO NOTHING;
            """,
            (
                row["maintenance_id"],
                equipment_key,
                date_key,
                row["issue_description"],
                row["maintenance_status"],
                float(row["maintenance_cost"]),
                row["performed_by"]
            )
        )


# --------------------------------------------------
# 9. LOG REJECTED RECORDS - DUPLICATE PREVENTION
# --------------------------------------------------

def log_rejected_records(cursor, rejected_records):

    if not rejected_records:

        print("\nNo rejected records to log.")
        return

    query = """
        INSERT INTO audit.etl_error_log (
            pipeline_name,
            source_table,
            record_identifier,
            error_message,
            raw_data
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING;
    """

    for record in rejected_records:

        cursor.execute(
            query,
            (
                record["pipeline_name"],
                record["source_table"],
                record["record_identifier"],
                record["error_message"],
                Json(record["raw_data"])
            )
        )

        if cursor.rowcount == 1:

            print(
                f"NEW ERROR LOGGED: "
                f"{record['record_identifier']}"
            )

        else:

            print(
                f"DUPLICATE ERROR SKIPPED: "
                f"{record['record_identifier']}"
            )

    print("\nRejected-record logging completed.")


# --------------------------------------------------
# 10. GET MAXIMUM PROCESSED TIMESTAMP
# --------------------------------------------------

def get_max_processed_timestamp(df):

    if df.empty:
        return None

    if "loaded_at" not in df.columns:
        return None

    timestamps = pd.to_datetime(
        df["loaded_at"],
        errors="coerce"
    ).dropna()

    if timestamps.empty:
        return None

    return timestamps.max().to_pydatetime()


# --------------------------------------------------
# 11. UPDATE WATERMARKS
# --------------------------------------------------

def update_watermarks(cursor, data):

    pipeline_names = {
        "energy": "energy_pipeline",
        "occupancy": "occupancy_pipeline",
        "equipment": "equipment_pipeline",
        "maintenance": "maintenance_pipeline"
    }

    rejected_records = data.get(
        "__rejected__",
        []
    )

    for name, pipeline_name in pipeline_names.items():

        timestamps = []

        valid_timestamp = get_max_processed_timestamp(
            data[name]
        )

        if valid_timestamp is not None:
            timestamps.append(valid_timestamp)

        for record in rejected_records:

            if record["pipeline_name"] != pipeline_name:
                continue

            raw_loaded_at = record["raw_data"].get(
                "loaded_at"
            )

            if raw_loaded_at is not None:

                timestamp = pd.to_datetime(
                    raw_loaded_at,
                    errors="coerce"
                )

                if not pd.isna(timestamp):

                    timestamps.append(
                        timestamp.to_pydatetime()
                    )

        if not timestamps:
            continue

        new_watermark = max(timestamps)

        cursor.execute(
            """
            UPDATE audit.etl_watermark
            SET
                last_processed_time = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE pipeline_name = %s
              AND last_processed_time < %s;
            """,
            (
                new_watermark,
                pipeline_name,
                new_watermark
            )
        )

        if cursor.rowcount == 1:

            print(
                f"Watermark updated: {pipeline_name} "
                f"-> {new_watermark}"
            )


# --------------------------------------------------
# 12. MAIN INCREMENTAL LOAD
# --------------------------------------------------

def load_incremental_data(connection, data):

    print(
        "\nStarting incremental warehouse loading..."
    )

    try:

        with connection.cursor() as cursor:

            print("\nLoading dimensions...")

            load_dim_dates(cursor, data)

            load_dim_buildings(
                cursor,
                data["energy"]
            )

            load_dim_rooms(
                cursor,
                data["energy"],
                data["occupancy"]
            )

            load_dim_equipment(
                cursor,
                data["equipment"]
            )

            print("\nLoading fact tables...")

            load_fact_energy(
                cursor,
                data["energy"]
            )

            load_fact_occupancy(
                cursor,
                data["occupancy"]
            )

            load_fact_maintenance(
                cursor,
                data["maintenance"]
            )

            print("\nLogging rejected records...")

            log_rejected_records(
                cursor,
                data.get("__rejected__", [])
            )

            print("\nUpdating watermarks...")

            update_watermarks(
                cursor,
                data
            )

        connection.commit()

        print("\n================================")
        print("INCREMENTAL LOAD SUCCESSFUL")
        print("================================")

        print(
            "Warehouse records loaded successfully."
        )

        print(
            "Rejected records processed successfully."
        )

        print(
            "Watermarks updated successfully."
        )

    except Exception as error:

        connection.rollback()

        print("\n================================")
        print("INCREMENTAL LOAD FAILED")
        print("================================")

        print("Error:", error)

        print(
            "All changes in this transaction were rolled back."
        )

        raise