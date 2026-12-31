import os
import psycopg2
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv

from transform import transform_data 
from load import load_data


# ==================================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ==================================================
# 2. DATABASE CONNECTION
# ==================================================

def get_connection():

    try:

        connection = psycopg2.connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            database=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD")
        )

        print("PostgreSQL connection successful!")

        return connection

    except psycopg2.Error as error:

        print("Database connection failed:", error)

        raise


# ==================================================
# 3. EXTRACT DATA FROM STAGING TABLES
# ==================================================

def extract_data(connection, table_name):

    # Only trusted, predefined staging table names
    allowed_tables = {
        "energy_raw",
        "occupancy_raw",
        "equipment_raw",
        "maintenance_raw"
    }

    if table_name not in allowed_tables:

        raise ValueError(
            f"Invalid staging table name: {table_name}"
        )

    query = f"SELECT * FROM staging.{table_name}"

    try:

        with connection.cursor() as cursor:

            cursor.execute(query)

            records = cursor.fetchall()

            columns = [
                description[0]
                for description in cursor.description
            ]

        dataframe = pd.DataFrame(
            records,
            columns=columns
        )

        print(
            f"{table_name}: "
            f"{len(dataframe)} records extracted"
        )

        return dataframe

    except psycopg2.Error as error:

        print(
            f"Extraction failed for {table_name}: {error}"
        )

        raise


# ==================================================
# 4. MAIN ETL PIPELINE
# ==================================================

def main():

    connection = None

    try:

        # ------------------------------------------
        # STEP 1: EXTRACT
        # ------------------------------------------

        print("\n========== EXTRACTION STARTED ==========")

        connection = get_connection()

        energy_df = extract_data(
            connection,
            "energy_raw"
        )

        occupancy_df = extract_data(
            connection,
            "occupancy_raw"
        )

        equipment_df = extract_data(
            connection,
            "equipment_raw"
        )

        maintenance_df = extract_data(
            connection,
            "maintenance_raw"
        )

        print("\nExtraction completed successfully!")

        # ------------------------------------------
        # STEP 2: TRANSFORM
        # ------------------------------------------

        print("\n========== TRANSFORMATION STARTED ==========")

        (
            energy_clean,
            occupancy_clean,
            equipment_clean,
            maintenance_clean
        ) = transform_data(
            energy_df,
            occupancy_df,
            equipment_df,
            maintenance_df
        )

        print("\nTransformation completed successfully!")

        # ------------------------------------------
        # STEP 3: DISPLAY CLEANED RECORD COUNTS
        # ------------------------------------------

        print("\n========== CLEANING SUMMARY ==========")

        print("Energy records:", len(energy_clean))

        print("Occupancy records:", len(occupancy_clean))

        print("Equipment records:", len(equipment_clean))

        print("Maintenance records:", len(maintenance_clean))

        total_records = (
            len(energy_clean)
            + len(occupancy_clean)
            + len(equipment_clean)
            + len(maintenance_clean)
        )

        print("Total cleaned records:", total_records)

        # ------------------------------------------
        # STEP 4: LOAD
        # ------------------------------------------

        print("\n========== LOADING STARTED ==========")

        load_data(
            energy_clean,
            occupancy_clean,
            equipment_clean,
            maintenance_clean
        )

        print("\n========== ETL PIPELINE COMPLETED ==========")

    except Exception as error:

        print("\nETL PIPELINE FAILED:", error)

        raise

    finally:

        if connection is not None:

            connection.close()

            print("\nExtraction connection closed!")


# ==================================================
# 5. PROGRAM EXECUTION
# ==================================================

if __name__ == "__main__":

    main()