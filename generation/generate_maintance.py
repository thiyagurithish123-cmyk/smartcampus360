import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(300)

equipment_ids = [f"EQ{number:03}" for number in range(1, 61)]
start_date = date(2026, 10, 1)
end_date = date(2026, 12, 21)
date_range_days = (end_date - start_date).days

issues = [
    "Air conditioner filter cleaning",
    "Air conditioner refrigerant leak",
    "Computer workstation not starting",
    "Projector lamp replacement",
    "Ceiling fan bearing noise",
    "Electrical outlet overheating",
    "Network switch connectivity issue",
    "Water dispenser leak",
    "Laboratory equipment calibration",
    "Emergency light battery replacement",
    "Classroom smart display not responding",
    "Ventilation fan motor repair",
]

statuses = ["Completed", "Pending", "In Progress"]
technicians = [
    "Facilities Team",
    "Electrical Services",
    "IT Support",
    "HVAC Team",
    "Campus Maintenance",
    "AV Support",
]

output_file = Path(__file__).resolve().parent.parent / "data" / "raw" / "maintenance.csv"
output_file.parent.mkdir(parents=True, exist_ok=True)

with output_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow([
        "maintenance_id",
        "equipment_id",
        "maintenance_date",
        "issue_description",
        "maintenance_status",
        "maintenance_cost",
        "performed_by",
    ])

    for record_number in range(1, 51):
        maintenance_date = start_date + timedelta(
            days=random.randint(0, date_range_days)
        )
        status = random.choice(statuses)
        cost = round(random.uniform(25, 1200), 2)
        writer.writerow([
            f"MNT{record_number:03}",
            random.choice(equipment_ids),
            maintenance_date.isoformat(),
            random.choice(issues),
            status,
            f"{cost:.2f}",
            random.choice(technicians),
        ])

print("Maintenance dataset created successfully!")
print("Saved at:", output_file)