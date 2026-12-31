import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(100)


# ==========================================
# 1. ROOM DETAILS
# ==========================================

rooms = {
    "R101": {"capacity": 60, "room_type": "Classroom"},
    "R102": {"capacity": 60, "room_type": "Classroom"},
    "R103": {"capacity": 40, "room_type": "Computer Lab"},

    "R201": {"capacity": 60, "room_type": "Classroom"},
    "R202": {"capacity": 50, "room_type": "Electronics Lab"},
    "R203": {"capacity": 40, "room_type": "Seminar Hall"},

    "R301": {"capacity": 60, "room_type": "Classroom"},
    "R302": {"capacity": 50, "room_type": "Library"},
    "R303": {"capacity": 40, "room_type": "Reading Room"},

    "R401": {"capacity": 100, "room_type": "Classroom"},
    "R402": {"capacity": 80, "room_type": "Computer Lab"},
    "R403": {"capacity": 60, "room_type": "Seminar Hall"},

    "R501": {"capacity": 40, "room_type": "Administration Office"},
    "R502": {"capacity": 40, "room_type": "Meeting Room"},
    "R503": {"capacity": 30, "room_type": "Classroom"}
}


# ==========================================
# 2. DATE RANGE
# ==========================================

start_date = date(2026, 10, 1)
end_date = date(2026, 12, 21)


# ==========================================
# 3. OUTPUT FILE PATH
# ==========================================

output_file = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "raw"
    / "occupancy.csv"
)


# ==========================================
# 4. GENERATE OCCUPANCY DATA
# ==========================================

with open(output_file, "w", newline="", encoding="utf-8") as file:

    writer = csv.writer(file)

    # CSV column headings
    writer.writerow([
        "reading_date",
        "room_id",
        "total_capacity",
        "occupied_count",
        "operating_hours",
        "room_type"
    ])

    current_date = start_date

    while current_date <= end_date:

        for room_id, details in rooms.items():

            capacity = details["capacity"]
            room_type = details["room_type"]

            # Generate random occupancy
            occupied = random.randint(0, capacity)

            # Generate operating hours
            operating_hours = random.randint(0, 10)

            # Write record
            writer.writerow([
                current_date,
                room_id,
                capacity,
                occupied,
                operating_hours,
                room_type
            ])

        current_date += timedelta(days=1)


# ==========================================
# 5. SUCCESS MESSAGE
# ==========================================

total_days = (end_date - start_date).days + 1

total_records = total_days * len(rooms)

print("Occupancy dataset created successfully!")

print("Saved at:", output_file)

print("Total rooms:", len(rooms))

print("Total days:", total_days)

print("Total records:", total_records)