import os
import psycopg2
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv

from incremental_transform import transform_incremental_data
from incremental_load import load_incremental_data
from logging_config import get_logger


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

logger = get_logger("SmartCampus360")


# --------------------------------------------------
# 2. DATABASE CONNECTION
# --------------------------------------------------

def get_connection():

    logger.info("Connecting to PostgreSQL database")

    connection = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    logger.info("PostgreSQL connection successful")

    return connection


# --------------------------------------------------
# 3. READ WATERMARK
# --------------------------------------------------

def get_watermark(connection, pipeline_name):

    query = """
        SELECT last_processed_time
        FROM audit.etl_watermark
        WHERE pipeline_name = %s;
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (pipeline_name,)
        )

        result = cursor.fetchone()

    if result is None:

        raise ValueError(
            f"Watermark not found for pipeline: {pipeline_name}"
        )

    logger.info(
        "%s watermark: %s",
        pipeline_name,
        result[0]
    )

    return result[0]


# --------------------------------------------------
# 4. INCREMENTAL EXTRACTION
# --------------------------------------------------

def extract_incremental_data(
    connection,
    table_name,
    pipeline_name
):

    allowed_tables = {
        "energy_raw",
        "occupancy_raw",
        "equipment_raw",
        "maintenance_raw"
    }

    if table_name not in allowed_tables:

        raise ValueError(
            f"Invalid staging table: {table_name}"
        )

    # Read last processed timestamp
    last_processed_time = get_watermark(
        connection,
        pipeline_name
    )

    print("\n--------------------------------")
    print(f"Pipeline: {pipeline_name}")
    print(f"Last watermark: {last_processed_time}")
    print("--------------------------------")

    logger.info(
        "%s incremental extraction started",
        pipeline_name
    )

    # Extract only new records
    query = f"""
        SELECT *
        FROM staging.{table_name}
        WHERE loaded_at > %s
        ORDER BY loaded_at;
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (last_processed_time,)
        )

        records = cursor.fetchall()

        columns = [
            description[0]
            for description in cursor.description
        ]

    # Convert records into DataFrame
    df = pd.DataFrame(
        records,
        columns=columns
    )

    print(
        f"New records extracted: {len(df)}"
    )

    logger.info(
        "%s records extracted from %s",
        len(df),
        table_name
    )

    return df


# --------------------------------------------------
# 5. MAIN ETL PIPELINE
# --------------------------------------------------

def main():

    connection = None

    logger.info("========================================")
    logger.info("INCREMENTAL ETL PIPELINE STARTED")
    logger.info("========================================")

    try:

        # ------------------------------------------
        # STEP 1: CONNECT TO DATABASE
        # ------------------------------------------

        connection = get_connection()

        print("\nPostgreSQL connection successful!")

        # ------------------------------------------
        # STEP 2: DEFINE PIPELINES
        # ------------------------------------------

        pipelines = {

            "energy": (
                "energy_raw",
                "energy_pipeline"
            ),

            "occupancy": (
                "occupancy_raw",
                "occupancy_pipeline"
            ),

            "equipment": (
                "equipment_raw",
                "equipment_pipeline"
            ),

            "maintenance": (
                "maintenance_raw",
                "maintenance_pipeline"
            )

        }

        # ------------------------------------------
        # STEP 3: EXTRACT DATA
        # ------------------------------------------

        logger.info("Starting incremental extraction")

        extracted_data = {}

        for name, (table_name, pipeline_name) in pipelines.items():

            extracted_data[name] = extract_incremental_data(
                connection,
                table_name,
                pipeline_name
            )

        # ------------------------------------------
        # STEP 4: TRANSFORM DATA
        # ------------------------------------------

        print("\n================================")
        print("STARTING TRANSFORMATION")
        print("================================")

        logger.info("Starting data transformation")

        transformed_data = transform_incremental_data(
            extracted_data
        )

        # Display transformation summary
        print("\nTransformation Summary")

        for name in [
            "energy",
            "occupancy",
            "equipment",
            "maintenance"
        ]:

            valid_count = len(transformed_data[name])

            print(
                f"{name}: {valid_count} valid records"
            )

            logger.info(
                "%s: %s valid records",
                name,
                valid_count
            )

        rejected_records = transformed_data.get(
            "__rejected__",
            []
        )

        print(
            f"Rejected records: {len(rejected_records)}"
        )

        logger.warning(
            "Total rejected records: %s",
            len(rejected_records)
        ) if rejected_records else logger.info(
            "No rejected records found"
        )

        # ------------------------------------------
        # STEP 5: LOAD DATA
        # ------------------------------------------

        print("\n================================")
        print("STARTING INCREMENTAL LOAD")
        print("================================")

        logger.info("Starting incremental data load")

        load_incremental_data(
            connection,
            transformed_data
        )

        logger.info("Incremental data load completed successfully")

        # ------------------------------------------
        # STEP 6: SUCCESS MESSAGE
        # ------------------------------------------

        print("\n================================")
        print("INCREMENTAL ETL SUCCESSFUL")
        print("================================")

        logger.info("INCREMENTAL ETL COMPLETED SUCCESSFULLY")

    except Exception:

        print("\n================================")
        print("INCREMENTAL ETL FAILED")
        print("================================")

        if connection is not None:
            connection.rollback()

        logger.exception("INCREMENTAL ETL FAILED")

        raise

    finally:

        if connection is not None:

            connection.close()

            print("\nDatabase connection closed.")

            logger.info("Database connection closed")


# --------------------------------------------------
# 6. PROGRAM ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":

    main()