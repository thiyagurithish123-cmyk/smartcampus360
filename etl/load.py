import os
import psycopg2
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv


# ==================================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ==================================================
# 2. DATABASE CONNECTION
# ==================================================

def get_connection():

    connection = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    print("Warehouse database connection successful!")

    return connection


# ==================================================
# 3. DATE KEY GENERATION
# ==================================================

def get_date_key(date_value):

    date_value = pd.to_datetime(date_value)

    return int(date_value.strftime("%Y%m%d"))


# ==================================================
# 4. LOAD DIM_DATE
# ==================================================

def load_dim_date(
    cursor,
    energy_df,
    occupancy_df,
    equipment_df,
    maintenance_df
):

    print("\nLoading dim_date...")

    all_dates = []

    all_dates.extend(
        energy_df["reading_date"].tolist()
    )

    all_dates.extend(
        occupancy_df["reading_date"].tolist()
    )

    all_dates.extend(
        equipment_df["purchase_date"].tolist()
    )

    all_dates.extend(
        maintenance_df["maintenance_date"].tolist()
    )

    unique_dates = sorted({
        pd.to_datetime(value).date()
        for value in all_dates
    })

    for current_date in unique_dates:

        date_key = get_date_key(current_date)

        cursor.execute("""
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
        """, (
            date_key,
            current_date,
            current_date.day,
            current_date.month,
            current_date.strftime("%B"),
            (current_date.month - 1) // 3 + 1,
            current_date.year,
            current_date.strftime("%A")
        ))

    print("dim_date loaded:", len(unique_dates))


# ==================================================
# 5. LOAD DIM_BUILDING
# ==================================================

def load_dim_building(cursor, energy_df):

    print("\nLoading dim_building...")

    buildings = sorted(
        energy_df["building_id"].unique()
    )

    for building_id in buildings:

        cursor.execute("""
            INSERT INTO dw.dim_building (
                building_id,
                building_name,
                building_type,
                location
            )
            VALUES (%s, %s, %s, %s)
        """, (
            building_id,
            f"Building {building_id}",
            None,
            None
        ))

    print("dim_building loaded:", len(buildings))


# ==================================================
# 6. LOAD DIM_ROOM
# ==================================================

def load_dim_room(cursor, occupancy_df, energy_df):

    print("\nLoading dim_room...")

    # Map each room to its building

    room_building = (
        energy_df[
            ["room_id", "building_id"]
        ]
        .drop_duplicates()
    )

    if room_building["room_id"].duplicated().any():

        raise ValueError(
            "A room is associated with multiple buildings."
        )

    room_building_map = dict(
        zip(
            room_building["room_id"],
            room_building["building_id"]
        )
    )

    # Get unique room details

    rooms = occupancy_df[
        ["room_id", "room_type", "total_capacity"]
    ].drop_duplicates(
        subset=["room_id"]
    )

    for _, row in rooms.iterrows():

        room_id = row["room_id"]

        building_id = room_building_map.get(room_id)

        if building_id is None:

            raise ValueError(
                f"Building not found for room: {room_id}"
            )

        cursor.execute("""
            SELECT building_key
            FROM dw.dim_building
            WHERE building_id = %s
        """, (building_id,))

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Building key not found: {building_id}"
            )

        building_key = result[0]

        cursor.execute("""
            INSERT INTO dw.dim_room (
                room_id,
                building_key,
                room_type,
                total_capacity
            )
            VALUES (%s, %s, %s, %s)
        """, (
            room_id,
            building_key,
            row["room_type"],
            int(row["total_capacity"])
        ))

    print("dim_room loaded:", len(rooms))


# ==================================================
# 7. LOAD DIM_EQUIPMENT
# ==================================================

def load_dim_equipment(cursor, equipment_df):

    print("\nLoading dim_equipment...")

    for _, row in equipment_df.iterrows():

        cursor.execute("""
            SELECT room_key
            FROM dw.dim_room
            WHERE room_id = %s
        """, (row["room_id"],))

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Room not found: {row['room_id']}"
            )

        room_key = result[0]

        purchase_date = pd.to_datetime(
            row["purchase_date"]
        ).date()

        cursor.execute("""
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            row["equipment_id"],
            room_key,
            row["equipment_type"],
            row["asset_tag"],
            row["equipment_status"],
            purchase_date,
            float(row["rated_power_kw"]),
            purchase_date,
            None,
            True
        ))

    print("dim_equipment loaded:", len(equipment_df))


# ==================================================
# 8. LOAD FACT_ENERGY
# ==================================================

def load_fact_energy(cursor, energy_df):

    print("\nLoading fact_energy...")

    for _, row in energy_df.iterrows():

        date_key = get_date_key(
            row["reading_date"]
        )

        cursor.execute("""
            SELECT
                b.building_key,
                r.room_key
            FROM dw.dim_building b
            JOIN dw.dim_room r
                ON r.building_key = b.building_key
            WHERE b.building_id = %s
              AND r.room_id = %s
        """, (
            row["building_id"],
            row["room_id"]
        ))

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Dimension keys not found for room {row['room_id']}"
            )

        building_key, room_key = result

        cursor.execute("""
            INSERT INTO dw.fact_energy (
                date_key,
                building_key,
                room_key,
                energy_kwh,
                rate_per_kwh,
                energy_cost
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            date_key,
            building_key,
            room_key,
            float(row["energy_kwh"]),
            float(row["rate_per_kwh"]),
            float(row["energy_cost"])
        ))

    print("fact_energy loaded:", len(energy_df))


# ==================================================
# 9. LOAD FACT_OCCUPANCY
# ==================================================

def load_fact_occupancy(cursor, occupancy_df):

    print("\nLoading fact_occupancy...")

    for _, row in occupancy_df.iterrows():

        date_key = get_date_key(
            row["reading_date"]
        )

        cursor.execute("""
            SELECT room_key
            FROM dw.dim_room
            WHERE room_id = %s
        """, (row["room_id"],))

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Room key not found: {row['room_id']}"
            )

        room_key = result[0]

        cursor.execute("""
            INSERT INTO dw.fact_occupancy (
                date_key,
                room_key,
                occupied_count,
                operating_hours
            )
            VALUES (%s, %s, %s, %s)
        """, (
            date_key,
            room_key,
            int(row["occupied_count"]),
            float(row["operating_hours"])
        ))

    print("fact_occupancy loaded:", len(occupancy_df))


# ==================================================
# 10. LOAD FACT_MAINTENANCE
# ==================================================

def load_fact_maintenance(cursor, maintenance_df):

    print("\nLoading fact_maintenance...")

    for _, row in maintenance_df.iterrows():

        cursor.execute("""
            SELECT equipment_key
            FROM dw.dim_equipment
            WHERE equipment_id = %s
              AND is_current = TRUE
        """, (row["equipment_id"],))

        result = cursor.fetchone()

        if result is None:

            raise ValueError(
                f"Equipment not found: {row['equipment_id']}"
            )

        equipment_key = result[0]

        date_key = get_date_key(
            row["maintenance_date"]
        )

        cursor.execute("""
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
        """, (
            row["maintenance_id"],
            equipment_key,
            date_key,
            row["issue_description"],
            row["maintenance_status"],
            float(row["maintenance_cost"]),
            row["performed_by"]
        ))

    print("fact_maintenance loaded:", len(maintenance_df))


# ==================================================
# 11. MAIN LOAD FUNCTION
# ==================================================

def load_data(
    energy_df,
    occupancy_df,
    equipment_df,
    maintenance_df
):

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        print("\nPreparing warehouse for initial load...")

        # Full refresh:
        # Remove old warehouse records before loading.
        # Staging tables are not affected.

        cursor.execute("""
            TRUNCATE TABLE
                dw.fact_maintenance,
                dw.fact_occupancy,
                dw.fact_energy,
                dw.dim_equipment,
                dw.dim_room,
                dw.dim_building,
                dw.dim_date
            RESTART IDENTITY
        """)

        # ------------------------------------------
        # LOAD DIMENSION TABLES
        # ------------------------------------------

        load_dim_date(
            cursor,
            energy_df,
            occupancy_df,
            equipment_df,
            maintenance_df
        )

        load_dim_building(
            cursor,
            energy_df
        )

        load_dim_room(
            cursor,
            occupancy_df,
            energy_df
        )

        load_dim_equipment(
            cursor,
            equipment_df
        )

        # ------------------------------------------
        # LOAD FACT TABLES
        # ------------------------------------------

        load_fact_energy(
            cursor,
            energy_df
        )

        load_fact_occupancy(
            cursor,
            occupancy_df
        )

        load_fact_maintenance(
            cursor,
            maintenance_df
        )

        # Commit all changes
        connection.commit()

        print("\n======================================")
        print("DATA WAREHOUSE LOADING SUCCESSFUL!")
        print("======================================")

    except Exception as error:

        if connection:

            connection.rollback()

        print("\nWarehouse loading failed:", error)

        raise

    finally:

        if connection:

            connection.close()

            print("\nWarehouse connection closed!")