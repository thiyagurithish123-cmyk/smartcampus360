import pandas as pd


# ==================================================
# 1. ENERGY DATA CLEANING
# ==================================================

def clean_energy_data(df):

    print("\nCleaning energy data...") 

    df = df.copy()

    # Remove exact duplicate records
    df = df.drop_duplicates()

    # Convert date column
    df["reading_date"] = pd.to_datetime(
        df["reading_date"],
        errors="coerce"
    )

    # Convert numeric columns
    numeric_columns = [
        "energy_kwh",
        "rate_per_kwh",
        "energy_cost"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Remove missing required values
    required_columns = [
        "reading_date",
        "building_id",
        "room_id",
        "energy_kwh",
        "rate_per_kwh",
        "energy_cost"
    ]

    df = df.dropna(
        subset=required_columns
    )

    # Remove empty IDs
    for column in ["building_id", "room_id"]:

        df[column] = df[column].astype(str).str.strip()

        df = df[df[column] != ""]

    # Validate numeric values
    df = df[
        (df["energy_kwh"] >= 0)
        & (df["rate_per_kwh"] >= 0)
        & (df["energy_cost"] >= 0)
    ]

    print("Energy cleaning completed!")

    return df.reset_index(drop=True)


# ==================================================
# 2. OCCUPANCY DATA CLEANING
# ==================================================

def clean_occupancy_data(df):

    print("\nCleaning occupancy data...")

    df = df.copy()

    # Remove exact duplicate records
    df = df.drop_duplicates()

    # Convert date
    df["reading_date"] = pd.to_datetime(
        df["reading_date"],
        errors="coerce"
    )

    # Convert numeric columns
    numeric_columns = [
        "total_capacity",
        "occupied_count",
        "operating_hours"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Remove missing required values
    required_columns = [
        "reading_date",
        "room_id",
        "room_type",
        "total_capacity",
        "occupied_count",
        "operating_hours"
    ]

    df = df.dropna(
        subset=required_columns
    )

    # Clean text columns
    df["room_id"] = df["room_id"].astype(str).str.strip()

    df["room_type"] = df["room_type"].astype(str).str.strip()

    df = df[
        (df["room_id"] != "")
        & (df["room_type"] != "")
    ]

    # Validate occupancy values
    df = df[
        (df["total_capacity"] > 0)
        & (df["occupied_count"] >= 0)
        & (df["occupied_count"] <= df["total_capacity"])
        & (df["operating_hours"] >= 0)
        & (df["operating_hours"] <= 24)
    ]

    # Capacity and room type should remain consistent
    room_details = df.groupby("room_id").agg(
        capacity_count=("total_capacity", "nunique"),
        type_count=("room_type", "nunique")
    )

    invalid_rooms = room_details[
        (room_details["capacity_count"] > 1)
        | (room_details["type_count"] > 1)
    ].index

    df = df[
        ~df["room_id"].isin(invalid_rooms)
    ]

    print("Occupancy cleaning completed!")

    return df.reset_index(drop=True)


# ==================================================
# 3. EQUIPMENT DATA CLEANING
# ==================================================

def clean_equipment_data(df):

    print("\nCleaning equipment data...")

    df = df.copy()

    # Remove exact duplicate records
    df = df.drop_duplicates()

    # Convert purchase date
    df["purchase_date"] = pd.to_datetime(
        df["purchase_date"],
        errors="coerce"
    )

    # Convert rated power
    df["rated_power_kw"] = pd.to_numeric(
        df["rated_power_kw"],
        errors="coerce"
    )

    # Remove missing required values
    required_columns = [
        "equipment_id",
        "room_id",
        "equipment_type",
        "asset_tag",
        "equipment_status",
        "purchase_date",
        "rated_power_kw"
    ]

    df = df.dropna(
        subset=required_columns
    )

    # Clean text columns
    text_columns = [
        "equipment_id",
        "room_id",
        "equipment_type",
        "asset_tag",
        "equipment_status"
    ]

    for column in text_columns:

        df[column] = df[column].astype(str).str.strip()

        df = df[df[column] != ""]

    # Validate rated power
    df = df[
        df["rated_power_kw"] > 0
    ]

    # Keep the last record for duplicate equipment IDs
    df = df.drop_duplicates(
        subset=["equipment_id"],
        keep="last"
    )

    print("Equipment cleaning completed!")

    return df.reset_index(drop=True)


# ==================================================
# 4. MAINTENANCE DATA CLEANING
# ==================================================

def clean_maintenance_data(df):

    print("\nCleaning maintenance data...")

    df = df.copy()

    # Remove exact duplicate records
    df = df.drop_duplicates()

    # Convert maintenance date
    df["maintenance_date"] = pd.to_datetime(
        df["maintenance_date"],
        errors="coerce"
    )

    # Convert maintenance cost
    df["maintenance_cost"] = pd.to_numeric(
        df["maintenance_cost"],
        errors="coerce"
    )

    # Remove missing required values
    required_columns = [
        "maintenance_id",
        "equipment_id",
        "maintenance_date",
        "maintenance_status",
        "maintenance_cost"
    ]

    df = df.dropna(
        subset=required_columns
    )

    # Clean text columns
    text_columns = [
        "maintenance_id",
        "equipment_id",
        "maintenance_status"
    ]

    for column in text_columns:

        df[column] = df[column].astype(str).str.strip()

        df = df[df[column] != ""]

    # Validate maintenance cost
    df = df[
        df["maintenance_cost"] >= 0
    ]

    # Keep the last record for duplicate maintenance IDs
    df = df.drop_duplicates(
        subset=["maintenance_id"],
        keep="last"
    )

    print("Maintenance cleaning completed!")

    return df.reset_index(drop=True)


# ==================================================
# 5. MAIN TRANSFORMATION FUNCTION
# ==================================================

def transform_data(
    energy_df,
    occupancy_df,
    equipment_df,
    maintenance_df
):

    print("\n========== TRANSFORMATION STARTED ==========")

    energy_clean = clean_energy_data(
        energy_df
    )

    occupancy_clean = clean_occupancy_data(
        occupancy_df
    )

    equipment_clean = clean_equipment_data(
        equipment_df
    )

    maintenance_clean = clean_maintenance_data(
        maintenance_df
    )

    print("\n========== TRANSFORMATION COMPLETED ==========")

    return (
        energy_clean,
        occupancy_clean,
        equipment_clean,
        maintenance_clean
    )