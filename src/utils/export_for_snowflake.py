"""
Export local processed data into Snowflake-ready CSV files.

Generates 4 CSVs in data/snowflake_export/:
  - games.csv              → GAMES table
  - plays.csv              → PLAYS table
  - separation_metrics.csv → SEPARATION_METRICS table
  - reaction_metrics.csv   → REACTION_METRICS table

Run from project root:
  python src/utils/export_for_snowflake.py
"""

import pandas as pd
import os

# Paths
SUPP_PATH     = "data/raw/supplementary_data.csv"
SEP_PATH      = "data/processed/all_weeks_separation.csv"
REACTION_PATH = "data/processed/all_weeks_reaction_time.csv"
OUTPUT_DIR    = "data/snowflake_export"

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("Loading source files...")
supp    = pd.read_csv(SUPP_PATH, low_memory=False)
sep     = pd.read_csv(SEP_PATH)
rxn     = pd.read_csv(REACTION_PATH)

# ── 1. GAMES ────────────────────────────────────────────────
print("\nPreparing games.csv...")
games = (
    supp[["game_id", "season", "week", "game_date",
          "home_team_abbr", "visitor_team_abbr"]]
    .drop_duplicates(subset=["game_id"])
)
games.to_csv(f"{OUTPUT_DIR}/games.csv", index=False)
print(f"  {len(games):,} rows")

# ── 2. PLAYS ────────────────────────────────────────────────
print("\nPreparing plays.csv...")

# Standardise play_action to Yes/No
supp["play_action"] = supp["play_action"].apply(
    lambda x: "Yes" if str(x).strip().lower() in ("true", "1", "yes") else "No"
)

plays = (
    supp[[
        "game_id", "play_id", "quarter", "game_clock", "down", "yards_to_go",
        "yardline_side", "yardline_number",
        "possession_team", "defensive_team",
        "offense_formation", "receiver_alignment",
        "route_of_targeted_receiver", "play_action",
        "dropback_type", "dropback_distance",
        "pass_result", "pass_length", "pass_location_type",
        "defenders_in_the_box", "team_coverage_man_zone", "team_coverage_type",
        "yards_gained", "expected_points_added",
        "pre_snap_home_score", "pre_snap_visitor_score",
        "play_description"
    ]]
    .drop_duplicates(subset=["game_id", "play_id"])
)

# Replace NA strings with empty so Snowflake treats them as NULL
plays = plays.where(plays.notna(), other=None)

plays.to_csv(f"{OUTPUT_DIR}/plays.csv", index=False)
print(f"  {len(plays):,} rows")

# ── 3. SEPARATION METRICS ───────────────────────────────────
print("\nPreparing separation_metrics.csv...")
sep_out = sep[["game_id", "play_id", "avg_separation", "min_separation",
               "max_separation", "avg_2nd_defender", "receiver"]]
sep_out.to_csv(f"{OUTPUT_DIR}/separation_metrics.csv", index=False)
print(f"  {len(sep_out):,} rows")

# ── 4. REACTION METRICS ─────────────────────────────────────
print("\nPreparing reaction_metrics.csv...")

# Rename column if it has a space
if "baseline speed" in rxn.columns:
    rxn = rxn.rename(columns={"baseline speed": "baseline_speed"})

# Rename defender_id column if named differently
if "nfl_id" in rxn.columns:
    rxn = rxn.rename(columns={"nfl_id": "defender_id"})
if "player_name" in rxn.columns:
    rxn = rxn.rename(columns={"player_name": "defender_name"})

rxn_out = rxn[["game_id", "play_id", "defender_id", "defender_name",
               "baseline_speed", "reaction_frame", "reaction_time",
               "avg_distance_to_receiver"]]

# Filter out invalid reaction times
rxn_out = rxn_out[rxn_out["reaction_time"] > 0]
rxn_out = rxn_out[rxn_out["reaction_time"] <= 10]

rxn_out.to_csv(f"{OUTPUT_DIR}/reaction_metrics.csv", index=False)
print(f"  {len(rxn_out):,} rows")

# ── Summary ─────────────────────────────────────────────────
print("\n" + "=" * 50)
print("SNOWFLAKE EXPORT COMPLETE")
print("=" * 50)
print(f"Output directory: {os.path.abspath(OUTPUT_DIR)}/")
print(f"  games.csv              — {len(games):,} rows")
print(f"  plays.csv              — {len(plays):,} rows")
print(f"  separation_metrics.csv — {len(sep_out):,} rows")
print(f"  reaction_metrics.csv   — {len(rxn_out):,} rows")
print("\nNext: Upload these 4 files to Snowflake via Snowsight Load Data")
