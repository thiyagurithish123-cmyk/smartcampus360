import json
import pandas as pd


# --------------------------------------------------
# 1. CLEAN TEXT COLUMNS
# --------------------------------------------------

def clean_text_columns(df, columns):
    """
    Remove leading and trailing spaces.
    Convert empty strings into missing values.
    """

    for column in columns:
        if column in df.columns:
            df[column] = (
                df[column]
                .astype("string")
                .str.strip()
                .replace("", pd.NA)
            )

    return df


# --------------------------------------------------
# 2. PREPARE DATAFRAME
# --------------------------------------------------

def prepare_dataframe(df, required_columns):
    """
    Make a safe copy of the DataFrame.
    Add missing expected columns.
    Preserve the original data for error logging.
    """

    df = df.copy().reset_index(drop=True)

    for column in required_columns:
        if column not in df.columns:
            df[column] = pd.NA

    raw_df = df.copy()

    return df, raw_df


# --------------------------------------------------
# 3. CHECK BUSINESS RULES
# --------------------------------------------------

def check_business_rule(row, rule):
    """
    Check one business validation rule.

    Supported operators:
    gt, ge, lt, le, eq, ne,
    gt_column, ge_column, lt_column, le_column
    """

    column = rule["column"]
    operator = rule["operator"]

    value = row[column]

    if pd.isna(value):
        return False

    if operator.endswith("_column"):
        other_value = row[rule["other_column"]]

        if pd.isna(other_value):
            return False

        if operator == "gt_column":
            return value > other_value

        if operator == "ge_column":
            return value >= other_value

        if operator == "lt_column":
            return value < other_value

        if operator == "le_column":
            return value <= other_value

    expected = rule["value"]

    if operator == "gt":
        return value > expected

    if operator == "ge":
        return value >= expected

    if operator == "lt":
        return value < expected

    if operator == "le":
        return value <= expected

    if operator == "eq":
        return value == expected

    if operator == "ne":
        return value != expected

    raise ValueError(f"Unsupported validation operator: {operator}")


# --------------------------------------------------
# 4. CREATE RECORD IDENTIFIER
# --------------------------------------------------

def create_record_identifier(row, identifier_columns):
    """
    Create a readable identifier for rejected records.
    """

    values = []

    for column in identifier_columns:

        value = row.get(column)

        if pd.isna(value):
            values.append("UNKNOWN")

        elif isinstance(value, (pd.Timestamp,)):
            values.append(value.isoformat())

        else:
            values.append(str(value))

    return "|".join(values)


# --------------------------------------------------
# 5. SPLIT VALID AND REJECTED RECORDS
# --------------------------------------------------

def split_valid_rejected(
    df,
    raw_df,
    required_columns,
    validation_rules,
    pipeline_name,
    source_table,
    identifier_columns
):
    """
    Separate valid and rejected records.

    Valid records:
        Returned for incremental warehouse loading.

    Rejected records:
        Returned for insertion into audit.etl_error_log.
    """

    if df.empty:
        return df.copy(), []

    valid_records = []
    rejected_records = []

    for index, row in df.iterrows():

        errors = []

        # ------------------------------------------
        # Check required columns
        # ------------------------------------------

        for column in required_columns:

            value = row[column]

            if pd.isna(value):
                errors.append(
                    f"Missing or invalid value: {column}"
                )

        # ------------------------------------------
        # Check business rules only when required
        # fields are present
        # ------------------------------------------

        if not errors:

            for rule in validation_rules:

                if check_business_rule(row, rule):

                    errors.append(rule["message"])

        # ------------------------------------------
        # Store rejected records
        # ------------------------------------------

        if errors:

            raw_row = raw_df.iloc[index]

            raw_json = json.loads(
                raw_row.to_json(date_format="iso")
            )

            identifier = create_record_identifier(
                row,
                identifier_columns
            )

            rejected_records.append({
                "pipeline_name": pipeline_name,
                "source_table": source_table,
                "record_identifier": identifier,
                "error_message": "; ".join(errors),
                "raw_data": raw_json
            })

        # ------------------------------------------
        # Store valid records
        # ------------------------------------------

        else:

            valid_records.append(row.to_dict())

    valid_df = pd.DataFrame(
        valid_records,
        columns=df.columns
    )

    valid_df = valid_df.reset_index(drop=True)

    return valid_df, rejected_records


# --------------------------------------------------
# 6. ENERGY TRANSFORMATION
# --------------------------------------------------

def transform_energy(df):

    required_columns = [
        "reading_date",
        "building_id",
        "room_id",
        "energy_kwh",
        "rate_per_kwh",
        "energy_cost",
        "loaded_at"
    ]

    df, raw_df = prepare_dataframe(
        df,
        required_columns
    )

    if df.empty:
        return df, []

    # Date conversion
    df["reading_date"] = pd.to_datetime(
        df["reading_date"],
        errors="coerce"
    ).dt.date

    df["loaded_at"] = pd.to_datetime(
        df["loaded_at"],
        errors="coerce"
    )

    # Numeric conversion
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

    # Text cleaning
    df = clean_text_columns(
        df,
        ["building_id", "room_id"]
    )

    # Business rules
    validation_rules = [
        {
            "column": "energy_kwh",
            "operator": "lt",
            "value": 0,
            "message": "Energy consumption cannot be negative"
        },
        {
            "column": "rate_per_kwh",
            "operator": "lt",
            "value": 0,
            "message": "Electricity rate cannot be negative"
        },
        {
            "column": "energy_cost",
            "operator": "lt",
            "value": 0,
            "message": "Energy cost cannot be negative"
        }
    ]

    valid_df, rejected = split_valid_rejected(
        df,
        raw_df,
        required_columns,
        validation_rules,
        "energy_pipeline",
        "energy_raw",
        ["reading_date", "building_id", "room_id"]
    )

    # Keep the latest valid record for each business key
    if not valid_df.empty:

        valid_df = (
            valid_df
            .sort_values("loaded_at", kind="stable")
            .drop_duplicates(
                subset=[
                    "reading_date",
                    "building_id",
                    "room_id"
                ],
                keep="last"
            )
            .reset_index(drop=True)
        )

    return valid_df, rejected


# --------------------------------------------------
# 7. OCCUPANCY TRANSFORMATION
# --------------------------------------------------

def transform_occupancy(df):

    required_columns = [
        "reading_date",
        "room_id",
        "room_type",
        "total_capacity",
        "occupied_count",
        "operating_hours",
        "loaded_at"
    ]

    df, raw_df = prepare_dataframe(
        df,
        required_columns
    )

    if df.empty:
        return df, []

    # Date conversion
    df["reading_date"] = pd.to_datetime(
        df["reading_date"],
        errors="coerce"
    ).dt.date

    df["loaded_at"] = pd.to_datetime(
        df["loaded_at"],
        errors="coerce"
    )

    # Numeric conversion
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

    # Text cleaning
    df = clean_text_columns(
        df,
        ["room_id", "room_type"]
    )

    # Business rules
    validation_rules = [
        {
            "column": "total_capacity",
            "operator": "le",
            "value": 0,
            "message": "Room capacity must be greater than zero"
        },
        {
            "column": "occupied_count",
            "operator": "lt",
            "value": 0,
            "message": "Occupied count cannot be negative"
        },
        {
            "column": "occupied_count",
            "operator": "gt_column",
            "other_column": "total_capacity",
            "message": "Occupied count cannot exceed room capacity"
        },
        {
            "column": "operating_hours",
            "operator": "lt",
            "value": 0,
            "message": "Operating hours cannot be negative"
        },
        {
            "column": "operating_hours",
            "operator": "gt",
            "value": 24,
            "message": "Operating hours cannot exceed 24"
        }
    ]

    valid_df, rejected = split_valid_rejected(
        df,
        raw_df,
        required_columns,
        validation_rules,
        "occupancy_pipeline",
        "occupancy_raw",
        ["reading_date", "room_id"]
    )

    # Keep the latest valid record for each business key
    if not valid_df.empty:

        valid_df = (
            valid_df
            .sort_values("loaded_at", kind="stable")
            .drop_duplicates(
                subset=["reading_date", "room_id"],
                keep="last"
            )
            .reset_index(drop=True)
        )

    return valid_df, rejected


# --------------------------------------------------
# 8. EQUIPMENT TRANSFORMATION
# --------------------------------------------------

def transform_equipment(df):

    required_columns = [
        "equipment_id",
        "room_id",
        "equipment_type",
        "asset_tag",
        "equipment_status",
        "purchase_date",
        "rated_power_kw",
        "loaded_at"
    ]

    df, raw_df = prepare_dataframe(
        df,
        required_columns
    )

    if df.empty:
        return df, []

    # Date conversion
    df["purchase_date"] = pd.to_datetime(
        df["purchase_date"],
        errors="coerce"
    ).dt.date

    df["loaded_at"] = pd.to_datetime(
        df["loaded_at"],
        errors="coerce"
    )

    # Numeric conversion
    df["rated_power_kw"] = pd.to_numeric(
        df["rated_power_kw"],
        errors="coerce"
    )

    # Text cleaning
    df = clean_text_columns(
        df,
        [
            "equipment_id",
            "room_id",
            "equipment_type",
            "asset_tag",
            "equipment_status"
        ]
    )

    # Business rules
    validation_rules = [
        {
            "column": "rated_power_kw",
            "operator": "le",
            "value": 0,
            "message": "Equipment rated power must be greater than zero"
        }
    ]

    valid_df, rejected = split_valid_rejected(
        df,
        raw_df,
        required_columns,
        validation_rules,
        "equipment_pipeline",
        "equipment_raw",
        ["equipment_id"]
    )

    # Do not remove equipment versions here.
    # The SCD Type 2 load function handles equipment changes.

    return valid_df, rejected


# --------------------------------------------------
# 9. MAINTENANCE TRANSFORMATION
# --------------------------------------------------

def transform_maintenance(df):

    required_columns = [
        "maintenance_id",
        "equipment_id",
        "maintenance_date",
        "issue_description",
        "maintenance_status",
        "maintenance_cost",
        "performed_by",
        "loaded_at"
    ]

    df, raw_df = prepare_dataframe(
        df,
        required_columns
    )

    if df.empty:
        return df, []

    # Date conversion
    df["maintenance_date"] = pd.to_datetime(
        df["maintenance_date"],
        errors="coerce"
    ).dt.date

    df["loaded_at"] = pd.to_datetime(
        df["loaded_at"],
        errors="coerce"
    )

    # Numeric conversion
    df["maintenance_cost"] = pd.to_numeric(
        df["maintenance_cost"],
        errors="coerce"
    )

    # Text cleaning
    df = clean_text_columns(
        df,
        [
            "maintenance_id",
            "equipment_id",
            "issue_description",
            "maintenance_status",
            "performed_by"
        ]
    )

    # Business rules
    validation_rules = [
        {
            "column": "maintenance_cost",
            "operator": "lt",
            "value": 0,
            "message": "Maintenance cost cannot be negative"
        }
    ]

    valid_df, rejected = split_valid_rejected(
        df,
        raw_df,
        required_columns,
        validation_rules,
        "maintenance_pipeline",
        "maintenance_raw",
        ["maintenance_id"]
    )

    # Keep the latest valid record for each maintenance ID
    if not valid_df.empty:

        valid_df = (
            valid_df
            .sort_values("loaded_at", kind="stable")
            .drop_duplicates(
                subset=["maintenance_id"],
                keep="last"
            )
            .reset_index(drop=True)
        )

    return valid_df, rejected


# --------------------------------------------------
# 10. MAIN INCREMENTAL TRANSFORMATION
# --------------------------------------------------

def transform_incremental_data(data):

    transformed = {}

    all_rejected = []

    # Energy
    transformed["energy"], rejected = transform_energy(
        data.get("energy", pd.DataFrame())
    )

    all_rejected.extend(rejected)

    # Occupancy
    transformed["occupancy"], rejected = transform_occupancy(
        data.get("occupancy", pd.DataFrame())
    )

    all_rejected.extend(rejected)

    # Equipment
    transformed["equipment"], rejected = transform_equipment(
        data.get("equipment", pd.DataFrame())
    )

    all_rejected.extend(rejected)

    # Maintenance
    transformed["maintenance"], rejected = transform_maintenance(
        data.get("maintenance", pd.DataFrame())
    )

    all_rejected.extend(rejected)

    # Rejected records for audit logging
    transformed["__rejected__"] = all_rejected

    return transformed