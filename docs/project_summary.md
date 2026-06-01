# NFL Pass Analytics — Project Summary

## Overview

An end-to-end data engineering and analytics platform that processes NFL player tracking data to analyze pass play effectiveness, receiver separation, and defender reaction times.

**Data Source**: NFL Big Data Bowl 2023 (Kaggle)
**Core Technologies**: Python/pandas (local pipeline), Databricks/PySpark (cloud pipeline), SQLite + PostgreSQL (databases), Snowflake (data warehouse), Power BI (dashboards)

---

## Dataset

### Source: NFL Big Data Bowl 2023

The dataset comes from the NFL Big Data Bowl 2023 Kaggle competition and contains frame-by-frame player tracking data for every pass play of the 2022 NFL regular season.

### Raw Files (`data/raw/`)

| File | Description |
|------|-------------|
| `supplementary_data.csv` | Game metadata and play context — the primary dimension table |
| `train/input_2023_w01.csv` through `input_2023_w18.csv` | Player tracking frames for each week (input/before-snap) |
| `train/output_2023_w01.csv` through `output_2023_w18.csv` | Player tracking frames for each week (output/after-snap) |

**Total**: 37 raw CSV files covering 18 weeks.

### Supplementary Data Columns (key fields)

| Column | Type | Description |
|--------|------|-------------|
| `game_id` | int | Unique game identifier |
| `play_id` | int | Unique play identifier within a game |
| `quarter`, `game_clock` | int, str | Game situation |
| `down`, `yards_to_go` | int | Down and distance |
| `yardline_side`, `yardline_number` | str, int | Field position (used to compute yards to endzone) |
| `possession_team`, `defensive_team` | str | Team abbreviations |
| `offense_formation` | str | e.g., SHOTGUN, SINGLEBACK |
| `receiver_alignment` | str | Receiver alignment pre-snap |
| `route_of_targeted_receiver` | str | Route run by the targeted receiver |
| `play_action` | str | Yes/No flag |
| `dropback_type`, `dropback_distance` | str, float | QB dropback details |
| `pass_result` | str | C=Complete, I=Incomplete, IN=Interception |
| `pass_length`, `pass_location_type` | str | Air yards and throw location |
| `defenders_in_the_box` | int | Pre-snap defensive alignment |
| `team_coverage_man_zone`, `team_coverage_type` | str | Man vs zone, coverage scheme |
| `yards_gained`, `expected_points_added` | int, float | Play outcome metrics |
| `pre_snap_home_score`, `pre_snap_visitor_score` | int | Score at snap |

### Tracking Data Columns (key fields)

Each input/output CSV row represents one player on one frame of one play:

| Column | Description |
|--------|-------------|
| `game_id`, `play_id`, `frame_id` | Composite key |
| `nfl_id` | Player ID |
| `player_name` | Player name |
| `player_role` | Role on this play: `Targeted Receiver`, `Defensive Coverage`, `Football`, etc. |
| `x`, `y` | Player position in yards (field coordinates) |
| `s` | Speed in yards/second |
| `a` | Acceleration |

### Scale
- **349 games**, **18,009 plays** in the full dataset
- Tracking data spans tens of millions of frames across all 18 weeks

---

## Computed Metrics

### Separation Metrics (play-level)

Computed per frame, then aggregated to the play level.

| Metric | Description |
|--------|-------------|
| `avg_separation` | Average Euclidean distance (yards) between the targeted receiver and the nearest defender across all frames in the play |
| `min_separation` | Tightest coverage moment — the closest a defender got |
| `max_separation` | Most open moment in the play |
| `avg_2nd_defender` | Average distance to the second-nearest defender |
| `receiver` | Name of the targeted receiver |

### Reaction Time Metrics (per defender per play)

| Metric | Description |
|--------|-------------|
| `defender_id`, `defender_name` | Which defender |
| `baseline_speed` | Mean defender speed in frames 10–15 (pre-release baseline) |
| `reaction_frame` | Frame number when the defender first exceeded the speed threshold for 2 consecutive frames |
| `reaction_time` | Seconds after ball release (frame 15) until reaction detected, with linear interpolation for sub-frame precision |
| `avg_distance_to_receiver` | Average distance from this defender to the targeted receiver throughout the play (used to identify the "nearest defender") |

**Reaction detection logic:**
- Threshold = `max(baseline_speed × 1.3, 1.5 yds/s)` — prevents false triggers from near-stationary defenders
- Requires 2 consecutive frames above threshold — filters single-frame noise spikes
- Linear interpolation between frames for fractional-second precision

---

## Processed Data

### Output Files (`data/processed/`)

| File | Rows | Description |
|------|------|-------------|
| `all_weeks_separation.csv` | 14,107 | Play-level separation metrics for all 18 weeks |
| `all_weeks_reaction_time.csv` | 70,062 | Per-defender reaction time records (valid reactions only) |
| `week1_separation.csv` | — | Week 1 only, likely from early exploratory runs |
| `separation_clean_for_gcs.csv` | — | Cleaned version used for GCP upload |

### SQLite Database (`data/nfl_analytics.db`)

The primary local storage. Contains all 4 tables:

| Table | Rows | Description |
|-------|------|-------------|
| `games` | 349 | One row per game |
| `plays` | 18,009 | One row per play with full context columns |
| `separation_metrics` | 14,107 | Play-level separation aggregates |
| `reaction_metrics` | 73,729 | Per-defender reaction times |

---

## Code: Local Python Pipeline (`src/`)

### `src/pipeline/load_data.py`
Loads all raw CSVs into memory.
- `load_supplementary()` — reads `supplementary_data.csv`
- `load_tracking_all_weeks()` — loops weeks 1–18, reads all `input_2023_wXX.csv` and `output_2023_wXX.csv`, concatenates into two combined DataFrames

### `src/pipeline/transform.py`
Core feature engineering module. Two main functions:

**`calculate_separation(tracking_df)`**
- Groups tracking data by `(game_id, play_id, frame_id)`
- For each frame: finds the `Targeted Receiver` player, finds all `Defensive Coverage` players, computes Euclidean distances from each defender to the receiver
- Returns per-frame records with `separation_min` and `separation_2nd`

**`calculate_reaction_time(tracking_df, release_frame=15, min_speed_threshold=1.5)`**
- Groups by `(game_id, play_id)`, then iterates over each defender
- Calculates baseline speed from frames 10–15
- Finds the first occurrence of 2 consecutive frames above `max(baseline × 1.3, 1.5 yds/s)` after frame 15
- Applies linear interpolation for sub-frame precision
- Also computes `avg_distance_to_receiver` by merging defender frames with receiver frames

### `src/pipeline/process_all_weeks.py`
Orchestrates the separation pipeline end-to-end:
1. Loads supplementary data + all 18 weeks of tracking
2. Calls `calculate_separation()`
3. Aggregates frame-level results to play-level (`avg`, `min`, `max` of `separation_min`, mean of `separation_2nd`)
4. Saves to `data/processed/all_weeks_separation.csv`

### `src/pipeline/process_reaction_time.py`
Orchestrates the reaction time pipeline:
1. Loads all 18 weeks of tracking
2. Calls `calculate_reaction_time()`
3. Saves to `data/processed/all_weeks_reaction_time.csv`

### `src/pipeline/load_to_db.py`
Loads all processed data into a local PostgreSQL database:
- Reads `sql/schema.sql` to create tables
- Loads `games`, `plays` from `supplementary_data.csv`
- Loads `separation_metrics` and `reaction_metrics` from the processed CSVs
- Connects to: `postgresql://postgres@localhost:5432/nfl_analytics`

### `src/pipeline/load_to_db_gcp.py`
Loads games and plays only to a GCP Cloud SQL (PostgreSQL) instance:
- Host: `34.29.49.15`, database: `nfl_analytics`
- Creates `games` and `plays` tables and loads them
- Used for a local vs cloud query performance comparison

### `src/pipeline/inspect_csv.py`
Utility script for exploring raw CSV structure.

### `src/pipeline/load_metrics_copy.py`
Alternate/backup loader script for metrics tables.

### `src/analysis/run_queries.py`
Executes the SQL queries in `sql/sample_queries.sql` against the local database and prints results.

### `src/analysis/compare_local.py`
Runs a timed aggregation query (`pass_result` breakdown) against local PostgreSQL and prints elapsed time.

### `src/analysis/compare_gcp.py`
Same query as above, run against GCP Cloud SQL. Used to benchmark local vs cloud query performance.

### `src/utils/create_architecture_diagram.py`
Script that generates the architecture diagram image in `docs/`.

### `src/utils/export_for_snowflake.py`
Prepares and exports 4 clean CSVs to `data/snowflake_export/` for upload to Snowflake:
- `games.csv` — from supplementary data
- `plays.csv` — full play context with 27 columns, `play_action` standardized to Yes/No, NAs replaced with NULL
- `separation_metrics.csv` — directly from `all_weeks_separation.csv`
- `reaction_metrics.csv` — from `all_weeks_reaction_time.csv`, filtered to `0 < reaction_time <= 10`

---

## SQL (`sql/`)

### `schema.sql` — PostgreSQL/SQLite schema
Defines all 4 tables (`games`, `plays`, `separation_metrics`, `reaction_metrics`) with primary keys and foreign keys. Also defines `vw_play_analysis` — a denormalized view joining all 4 tables with computed fields:
- `yards_to_endzone` (computed from `yardline_side` + `yardline_number`)
- `field_zone` (Red Zone / Midfield / Own Territory)
- `is_complete` (binary flag from `pass_result = 'C'`)
- Nearest defender join using `DISTINCT ON` ordered by `avg_distance_to_receiver ASC`

### `snowflake_schema.sql` — Snowflake DDL
Equivalent schema for Snowflake with uppercase column names. Includes `VW_PLAY_ANALYSIS` view using Snowflake's `QUALIFY ROW_NUMBER()` syntax (instead of PostgreSQL's `DISTINCT ON`).

### `snowflake_load.sql`
Snowflake data loading commands for staging and copying the 4 exported CSVs into Snowflake tables.

### `sample_queries.sql` — Basic analytical queries

| Query | What It Answers |
|-------|----------------|
| Q1 | Top 10 receivers by average separation (min 20 targets) |
| Q2 | Completion rate and avg yards by coverage tightness (tight / moderate / open) |
| Q3 | Top 10 fastest-reacting defenders by average reaction time |
| Q4 | Formation effectiveness: completion %, avg yards, avg separation by offense formation |
| Q5 | Coverage type vs avg reaction time and completion rate allowed |

### `advanced_sql_queries.sql` — Deep analytical queries

| Query | What It Answers |
|-------|----------------|
| Q1 | Fast vs slow reacting defenders — does reaction speed actually reduce completion % and yards allowed? (NTILE bucketing into terciles) |
| Q2 | Separation vs target rate — do QBs throw to receivers with less separation? (min 30 targets) |
| Q3 | Down & distance impact on separation — is coverage tighter on obvious passing downs? |
| Q4 | Best separation creators in tight coverage — who gains the most space from a tight start? (min 50 plays with min_separation < 3 yds) |
| Q5 | Red Zone vs Midfield — does separation matter more in the red zone? (uses actual field position) |
| Q6 | Baseline defender speed vs reaction time — are faster defenders faster to react? (pre-snap speed buckets) |

---

## Cloud Pipeline: Databricks Notebooks (`notebooks/databricks/`)

The full cloud version of the pipeline, implementing Medallion Architecture on Databricks with Delta Lake. The local pandas pipeline and this PySpark pipeline are parallel implementations of the same logic.

### `01_bronze_ingestion.py`
- Creates `workspace.bronze`, `workspace.silver`, `workspace.gold` schemas
- Reads pre-uploaded tables from `workspace.default.*`
- Adds lineage metadata columns (`_ingested_at`, `_source_table`, `_layer`) to each table
- Writes to Delta tables: `workspace.bronze.supplementary_data`, `workspace.bronze.separation_metrics`, `workspace.bronze.reaction_metrics`

### `02_silver_transformation.py`
- Reads from Bronze Delta tables
- For each table: casts all columns to correct types, standardizes values, removes invalid records, drops duplicates on primary key
- Supplementary: uppercase `pass_result`, standardize `play_action` to Yes/No, filter null game_id/play_id
- Separation: remove negatives and > 30 yard outliers
- Reaction time: filter to `0 < reaction_time <= 10`
- Runs a data quality report (null counts, pass result distribution, reaction time distribution)
- Writes to `workspace.silver.*` Delta tables

### `03_gold_aggregation.py`
- Reads from Silver Delta tables
- Creates: `workspace.gold.games`, `workspace.gold.plays`, `workspace.gold.separation_metrics`, `workspace.gold.reaction_metrics`
- Creates `workspace.gold.play_analysis` — a fully denormalized wide table joining all 4, with:
  - `yards_to_endzone` and `field_zone` computed columns
  - `is_complete` binary flag
  - `pass_outcome` readable label (Complete / Incomplete / Interception)
  - Nearest defender per play identified using `ROW_NUMBER()` window function ordered by `avg_distance_to_receiver`
- Validates with: total plays, completion rate (~68% expected), field zone distribution, top routes by completion rate
- Includes Power BI connection instructions (Get Data → Databricks → Server hostname + HTTP path)

---

## Exploratory Notebook (`notebooks/01_explore_single_play.ipynb`)
A Jupyter notebook for early exploratory analysis of a single play. Used to validate the tracking data structure and visualize player positions/movements before building the full pipeline.

---

## Architecture Diagram

`docs/architecture_diagram.png` — visual overview of the full pipeline flow:
```
Kaggle CSVs → Python/PySpark → Delta Lake (Bronze/Silver/Gold) → Snowflake → Power BI
```

---

## Current State Summary

### What Is Complete
- All raw data is present locally (37 CSV files)
- Separation metrics computed for all 18 weeks → `all_weeks_separation.csv` (14,107 plays)
- Reaction time metrics computed for all 18 weeks → `all_weeks_reaction_time.csv` (70,062 records)
- SQLite database fully populated with all 4 tables
- All SQL queries written (sample + advanced)
- All Databricks notebooks written (Bronze, Silver, Gold)
- Snowflake schema and load scripts written
- GCP Cloud SQL instance set up with games/plays loaded (for performance comparison)

### What Is Not Yet Done
- `data/snowflake_export/` does not exist — `export_for_snowflake.py` has not been run; Snowflake has not been loaded
- `data/features/` directory is empty — ML feature engineering was planned but not started
- Power BI dashboard — described in README as a 6-page dashboard; no `.pbix` file is present in the repository
- GCP Cloud SQL only has `games` and `plays` loaded — metrics tables were not uploaded there

---

## Dependencies (`requirements.txt`)

```
pandas
numpy
matplotlib
seaborn
sqlalchemy
```

Additional libraries used but not in requirements.txt: `psycopg2` (PostgreSQL driver), `pyspark` (Databricks only).

Python version: 3.10 (`.venv` is Python 3.10)
