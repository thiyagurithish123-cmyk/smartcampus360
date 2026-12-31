import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

buildings = {
    "B001": ["R101", "R102", "R103"],
    "B002": ["R201", "R202", "R203"],
    "B003": ["R301", "R302", "R303"],
    "B004": ["R401", "R402", "R403"],
    "B005": ["R501", "R502", "R503"]
}

start_date = date(2026, 10, 1)
end_date = date(2026, 12, 21)

output_file = Path(__file__).resolve().parent.parent / "data" / "raw" / "energy.csv"

with open(output_file, "w", newline="") as file:
    writer = csv.writer(file)

    writer.writerow([
        "reading_date",
        "building_id",
        "room_id",
        "energy_kwh",
        "rate_per_kwh",
        "energy_cost",
        "source"
    ])

    current_date = start_date

    while current_date <= end_date:

        for building_id, rooms in buildings.items():

            for room_id in rooms:

                energy = round(random.uniform(10, 80), 2)
                rate = 8.0
                cost = round(energy * rate, 2)

                writer.writerow([
                    current_date,
                    building_id,
                    room_id,
                    energy,
                    rate,
                    cost,
                    "Smart Meter"
                ])

        current_date += timedelta(days=1)

print("Energy dataset created successfully!")
print("Saved at:", output_file)