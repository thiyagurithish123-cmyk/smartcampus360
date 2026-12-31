import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(200)

rooms = [
    "R101", "R102", "R103",
    "R201", "R202", "R203",
    "R301", "R302", "R303",
    "R401", "R402", "R403",
    "R501", "R502", "R503"
]

equipment_types = {
    "AC": 2.0,
    "Computer": 0.3,
    "Projector": 0.25,
    "Fan": 0.075
}

output_file = Path(__file__).resolve().parent.parent / "data" / "raw" / "equipment.csv"

with open(output_file, "w", newline="") as file:
    writer = csv.writer(file)

    writer.writerow([
        "equipment_id",
        "room_id",
        "equipment_type",
        "asset_tag",
        "equipment_status",
        "purchase_date",
        "rated_power_kw"
    ])

    equipment_number = 1

    for room_id in rooms:

        for equipment_type, power in equipment_types.items():

            equipment_status = random.choice([
                "Working", "Working", "Under Maintenance"
            ])

            purchase_date = date(2020, 1, 1) + timedelta(
                days=random.randint(0, 2000)
            )

            writer.writerow([
                f"EQ{equipment_number:03}",
                room_id,
                equipment_type,
                f"ASSET-{equipment_number:03}",
                equipment_status,
                purchase_date,
                power
            ])

            equipment_number += 1

print("Equipment dataset created successfully!")
print("Saved at:", output_file)