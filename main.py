import sys
from pathlib import Path

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent
ETL_DIR = BASE_DIR / "etl"

sys.path.insert(0, str(ETL_DIR))


# ==================================================
# 2. IMPORT ETL PIPELINES
# ==================================================

from extract import main as run_full_load
from incremental_extract import main as run_incremental_load
from logging_config import get_logger


# ==================================================
# 3. LOGGER CONFIGURATION
# ==================================================

logger = get_logger("SmartCampus360")


# ==================================================
# 4. DISPLAY MENU
# ==================================================

def display_menu():

    print("\n======================================")
    print("       SMARTCAMPUS 360")
    print("       ETL PIPELINE MANAGER")
    print("======================================")

    print("\n1. Initial Full Load")
    print("2. Incremental Load")
    print("3. Exit")

    print("\n======================================")


# ==================================================
# 5. MAIN FUNCTION
# ==================================================

def main():

    display_menu()

    choice = input(
        "Select an option (1/2/3): "
    ).strip()

    if choice == "1":

        print("\nWARNING: Initial Full Load selected.")
        print("Existing warehouse data will be truncated.")

        confirmation = input(
            "Are you sure? Type YES to continue: "
        ).strip()

        if confirmation != "YES":

            print("\nFull load cancelled.")
            logger.warning("Full load cancelled by user")
            return

        try:

            logger.info("Initial full load started")

            run_full_load()

            print("\nInitial Full Load completed successfully!")
            logger.info("Initial full load completed successfully")

        except Exception:

            print("\nInitial Full Load failed!")
            logger.exception("Initial full load failed")

    elif choice == "2":

        try:

            logger.info("Incremental load started")

            print("\nStarting Incremental Load...")

            run_incremental_load()

            print("\nIncremental Load completed successfully!")
            logger.info("Incremental load completed successfully")

        except Exception:

            print("\nIncremental Load failed!")
            logger.exception("Incremental load failed")

    elif choice == "3":

        print("\nExiting SmartCampus 360 ETL Manager.")
        logger.info("ETL manager closed")

    else:

        print("\nInvalid option. Please select 1, 2 or 3.")
        logger.warning("Invalid menu option: %s", choice)


# ==================================================
# 6. PROGRAM ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()