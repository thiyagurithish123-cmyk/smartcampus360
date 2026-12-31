# SmartCampus 360
## Intelligent Campus Energy and Infrastructure Analytics Platform

### 1. Project Overview
SmartCampus 360 is a data engineering and analytics project designed to monitor and analyze campus energy consumption, room occupancy, equipment status, and maintenance activities.

The platform collects data from CSV files, processes it using Python ETL pipelines, stores cleaned data in PostgreSQL, and presents interactive dashboards using Power BI.

### 2. Project Objectives
- Monitor campus energy consumption.
- Analyze room occupancy and utilization.
- Track equipment status and maintenance activities.
- Build automated full and incremental ETL pipelines.
- Maintain historical equipment changes using SCD Type 2.
- Identify invalid records and maintain ETL error logs.
- Visualize campus performance through Power BI dashboards.

### 3. Technology Stack
| Technology | Purpose |
|---|---|
| Python | ETL development |
| Pandas | Data transformation |
| Psycopg2 | PostgreSQL connectivity |
| PostgreSQL | Data warehouse |
| SQL | Data validation and querying |
| Power BI | Interactive dashboards |
| VS Code | Development environment |
| Git and GitHub | Version control |

### 4. System Architecture

CSV Source Files  
↓  
Python ETL Pipeline  
↓  
Data Extraction and Transformation  
↓  
PostgreSQL Staging Tables  
↓  
Data Warehouse  
↓  
Power BI Dashboards

### 5. Database Architecture

PostgreSQL database: `smartcampus360`

**Staging schema**
- energy_raw
- occupancy_raw
- equipment_raw
- maintenance_raw

**Data Warehouse schema**
- dim_date
- dim_building
- dim_room
- dim_equipment
- fact_energy
- fact_occupancy
- fact_maintenance

**Audit schema**
- etl_watermark
- etl_error_log

### 6. ETL Pipeline

**Full Load**
- Extract source records from staging tables.
- Clean and transform the data.
- Load dimensions and fact tables.
- Perform the initial warehouse load.

**Incremental Load**
- Read the last processed timestamp from the watermark table.
- Extract only new staging records.
- Validate and transform incoming records.
- Load new or updated records.
- Update watermarks after successful processing.

### 7. Data Engineering Features
- Full and incremental ETL processing.
- Data validation and rejection handling.
- ETL error logging using PostgreSQL JSONB.
- Incremental extraction using timestamps.
- SCD Type 2 for equipment history.
- UPSERT for energy records.
- Duplicate prevention.
- Python logging.
- Centralized ETL execution using `main.py`.

### 8. Power BI Dashboards

**Dashboard 1 – Energy Analytics**
- Total energy consumption.
- Total energy cost.
- Average daily energy.
- Daily energy consumption trend.
- Energy consumption by building.
- Energy cost by building.

**Dashboard 2 – Occupancy Analytics**
- Total occupied people.
- Campus occupancy rate.
- Total number of rooms.
- Daily occupancy trend.
- Occupancy by building.
- Occupancy by room type.

**Dashboard 3 – Equipment & Maintenance Analytics**
- Total equipment.
- Total maintenance records.
- Total maintenance cost.
- Average maintenance cost.
- Equipment status distribution.
- Maintenance cost by building.
- Maintenance records by status.
- Daily maintenance trend.

### 9. Project Execution

Activate the Python virtual environment:

```powershell
.\smart360\Scripts\Activate.ps1
```

Run the main application:

```powershell
python main.py
```

Select the required execution mode:

1. Initial Full Load
2. Incremental Load
3. Exit

**Note:** Initial Full Load truncates and rebuilds warehouse tables. Use it only when a full rebuild is intended.

### 10. Project Testing
The project includes:
- ETL execution testing.
- Incremental extraction testing.
- Data validation testing.
- Duplicate record checking.
- SCD Type 2 testing.
- UPSERT testing.
- Error logging verification.
- Watermark verification.
- PostgreSQL record-count validation.
- Power BI refresh testing.

### 11. Expected Outcomes
SmartCampus 360 provides a centralized platform for campus infrastructure analytics, supporting energy monitoring, occupancy analysis, equipment tracking, and maintenance cost analysis.

### 12. Future Enhancements
- AWS S3 cloud data storage.
- AWS Glue for cloud ETL processing.
- Amazon Redshift for cloud data warehousing.
- Automated pipeline scheduling.
- Real-time IoT sensor integration.
- AI-based energy consumption forecasting.

---
**Project:** SmartCampus 360  
**Domain:** Data Engineering and Business Intelligence  
**Database:** PostgreSQL  
**Visualization:** Power BI