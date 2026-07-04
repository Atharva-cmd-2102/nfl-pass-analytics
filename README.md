# NFL Pass Analytics Pipeline

An end-to-end data engineering and analytics platform that processes NFL player tracking data to analyze pass play effectiveness, receiver separation, and defender reaction times.

Built using **Databricks** (Medallion Architecture), **Snowflake** (Data Warehouse), and **Power BI** (Dashboard).

![Architecture Diagram](docs/architecture_diagram.png)

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Data Source | NFL Big Data Bowl (Kaggle) | Raw player tracking data (2023 season) |
| Processing | Databricks (PySpark) | Medallion Architecture: Bronze → Silver → Gold |
| Storage | Delta Lake | ACID-compliant data lake tables |
| Warehouse | Snowflake | Analytical data warehouse with SQL views |
| Local Alternative | Python/pandas + PostgreSQL | Standalone local pipeline |
| Visualization | Power BI | 6-page interactive dashboard |

## Architecture

The pipeline follows a **Medallion Architecture** pattern:

**Bronze Layer** — Raw data ingestion with lineage metadata
- 36 tracking CSVs (18 weeks x input/output) + supplementary game data
- Stored as Delta tables in Databricks

**Silver Layer** — Feature engineering (pure PySpark)
- **Separation Metrics**: Euclidean distance from targeted receiver to nearest defender, calculated per frame
- **Reaction Time Metrics**: Defender reaction detection using speed thresholds with 2-consecutive-frame validation and linear interpolation

**Gold Layer** — Aggregated, analytics-ready tables
- Play-level separation aggregates (avg, min, max)
- Nearest-defender reaction time per play
- Fully denormalized `play_analysis` table for BI

**Snowflake** — Final warehouse destination with `VW_PLAY_ANALYSIS` analytical view

## Key Metrics

| Metric | Description |
|--------|-------------|
| `avg_separation` | Average distance (yards) between targeted receiver and nearest defender across all frames |
| `min_separation` | Tightest coverage point during the play |
| `reaction_time` | Time (seconds) after ball release until defender speed exceeds threshold for 2 consecutive frames |
| `avg_distance_to_receiver` | Average defender-to-receiver distance throughout the play |
| `expected_points_added` | Play-level EPA from NFL data |

## Project Structure

```
nfl-pass-analytics/
├── notebooks/
│   ├── databricks/
│   │   ├── 01_bronze_ingestion.py      # Raw data → Delta tables
│   │   ├── 02_silver_transformation.py # Feature engineering (PySpark)
│   │   └── 03_gold_aggregation.py      # Aggregation + export
│   └── 01_explore_single_play.ipynb    # Exploratory analysis
├── sql/
│   ├── schema.sql                      # PostgreSQL schema (local)
│   ├── snowflake_schema.sql            # Snowflake DDL + views
│   ├── snowflake_load.sql              # Snowflake data loading
│   ├── advanced_sql_queries.sql        # Analytical queries
│   └── sample_queries.sql              # Basic queries
├── src/
│   ├── pipeline/                       # Local Python pipeline
│   │   ├── load_data.py                # CSV loading
│   │   ├── transform.py                # Feature engineering (pandas)
│   │   ├── load_to_db.py               # PostgreSQL loading
│   │   ├── process_all_weeks.py        # Separation orchestration
│   │   └── process_reaction_time.py    # Reaction time orchestration
│   ├── analysis/
│   │   └── run_queries.py              # Execute SQL queries
│   └── utils/
│       └── create_architecture_diagram.py
├── data/
│   ├── raw/                            # Bronze: raw CSVs
│   └── processed/                      # Silver: transformed CSVs
├── docs/
│   └── architecture_diagram.png
└── requirements.txt
```

## Setup & Running

### 1. Download the Data

Raw data is not included in this repository (817 MB). Download the NFL Big Data Bowl 2023 dataset from Kaggle and place the files as follows:

```
data/raw/supplementary_data.csv
data/raw/train/input_2023_w01.csv  ...  input_2023_w18.csv
data/raw/train/output_2023_w01.csv ...  output_2023_w18.csv
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
# Edit .env and fill in your database passwords
```

Then load the variables before running any script (`source .env` on Mac/Linux, or set them in your shell on Windows).

### Option A: Cloud Pipeline (Databricks + Snowflake)

1. **Databricks Community Edition** (free): Upload raw CSVs to DBFS, run notebooks 01 → 02 → 03
2. **Snowflake** (30-day trial): Run `snowflake_schema.sql`, then `snowflake_load.sql` with exported Gold CSVs
3. **Power BI**: Connect to Snowflake using the built-in connector, use `VW_PLAY_ANALYSIS` view

### Option B: Local Pipeline (Python + PostgreSQL)

```bash
pip install -r requirements.txt

# Process raw tracking data
cd src/pipeline
python process_all_weeks.py        # ~10 min — separation metrics
python process_reaction_time.py    # ~10 min — reaction time metrics

# Load to PostgreSQL
python load_to_db.py

# Run analytical queries
cd ../analysis
python run_queries.py
```

## Data Source

NFL Big Data Bowl 2023 competition data from Kaggle. Contains player tracking data for the 2023 NFL season (18 weeks, ~350 games) with frame-by-frame position, speed, and acceleration data for every player on every pass play.

## Dashboard

6-page Power BI dashboard connected to Snowflake:


1. **Executive Overview** — KPI cards, pass result distribution, trends
   <img width="2075" height="1169" alt="Screenshot 2026-07-04 125423" src="https://github.com/user-attachments/assets/f9e3c300-efab-45f6-a939-9854c9655d33" />

2. **Route & Formation** — Route effectiveness, formation heatmap
   <img width="2075" height="1168" alt="Screenshot 2026-07-04 125435" src="https://github.com/user-attachments/assets/15582694-3931-4759-836b-d39997ba9c62" />

3. **Defensive Coverage** — Man vs zone, coverage type analysis
  <img width="2073" height="1167" alt="Screenshot 2026-07-04 125443" src="https://github.com/user-attachments/assets/1c928146-fb8f-45c6-9e74-428ec86265a4" />
   
4. **Situational Analysis** — Down & distance, field position, quarter
    <img width="2079" height="1167" alt="Screenshot 2026-07-04 125451" src="https://github.com/user-attachments/assets/3af939f5-1ccf-4311-8e5a-81be47c41007" />

5. **Team Comparison** — Offensive and defensive team rankings
    <img width="2077" height="1164" alt="Screenshot 2026-07-04 125502" src="https://github.com/user-attachments/assets/b5401e05-3c98-4a55-b52a-edf8b9076bf4" />

