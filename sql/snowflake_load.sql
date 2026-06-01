-- ============================================================
-- NFL Pass Analytics - Snowflake Data Loading
-- ============================================================
-- Load Gold-layer CSVs exported from Databricks into Snowflake tables
-- ============================================================

USE DATABASE NFL_ANALYTICS;
USE SCHEMA PUBLIC;
USE WAREHOUSE NFL_WH;

-- ============================================================
-- 1. Create file format for CSVs
-- ============================================================

CREATE OR REPLACE FILE FORMAT NFL_CSV_FORMAT
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NULL', 'null', 'None')
    TRIM_SPACE = TRUE
    ERROR_ON_COLUMN_COUNT_MISMATCH = FALSE;

-- ============================================================
-- 2. Create internal stage for file uploads
-- ============================================================

CREATE OR REPLACE STAGE NFL_STAGE
    FILE_FORMAT = NFL_CSV_FORMAT;

-- ============================================================
-- 3. Upload files to stage
-- ============================================================
-- Run these PUT commands from SnowSQL CLI or upload via Snowflake web UI:
--
-- PUT file://path/to/games.csv @NFL_STAGE/games;
-- PUT file://path/to/plays.csv @NFL_STAGE/plays;
-- PUT file://path/to/separation_metrics.csv @NFL_STAGE/separation;
-- PUT file://path/to/reaction_metrics.csv @NFL_STAGE/reaction;
--
-- Alternative: Use the Snowflake web UI:
-- 1. Go to Data > Databases > NFL_ANALYTICS > PUBLIC > Stages > NFL_STAGE
-- 2. Click "Upload" and select the CSV files

-- ============================================================
-- 4. Load data into tables
-- ============================================================

-- Load games
COPY INTO GAMES
FROM @NFL_STAGE/games
FILE_FORMAT = NFL_CSV_FORMAT
ON_ERROR = 'CONTINUE';

-- Load plays
COPY INTO PLAYS
FROM @NFL_STAGE/plays
FILE_FORMAT = NFL_CSV_FORMAT
ON_ERROR = 'CONTINUE';

-- Load separation metrics
COPY INTO SEPARATION_METRICS
FROM @NFL_STAGE/separation
FILE_FORMAT = NFL_CSV_FORMAT
ON_ERROR = 'CONTINUE';

-- Load reaction metrics
COPY INTO REACTION_METRICS
FROM @NFL_STAGE/reaction
FILE_FORMAT = NFL_CSV_FORMAT
ON_ERROR = 'CONTINUE';

-- ============================================================
-- 5. Validate loaded data
-- ============================================================

SELECT 'GAMES' AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM GAMES
UNION ALL
SELECT 'PLAYS', COUNT(*) FROM PLAYS
UNION ALL
SELECT 'SEPARATION_METRICS', COUNT(*) FROM SEPARATION_METRICS
UNION ALL
SELECT 'REACTION_METRICS', COUNT(*) FROM REACTION_METRICS;

-- Verify the analytical view works
SELECT COUNT(*) AS PLAY_ANALYSIS_ROWS FROM VW_PLAY_ANALYSIS;

-- Spot check: completion rate
SELECT
    ROUND(SUM(IS_COMPLETE) * 100.0 / COUNT(*), 1) AS COMPLETION_PCT
FROM VW_PLAY_ANALYSIS;
