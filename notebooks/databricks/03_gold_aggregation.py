# Databricks notebook source
# MAGIC %md
# MAGIC # 03 - Gold Layer: Aggregation & Enrichment
# MAGIC **NFL Pass Analytics Pipeline - Medallion Architecture**
# MAGIC
# MAGIC This notebook creates Gold-layer tables ready for Snowflake and Power BI:
# MAGIC 1. **gold.games** — Deduplicated game records
# MAGIC 2. **gold.plays** — Play-level records with all context columns
# MAGIC 3. **gold.separation_metrics** — Play-level separation aggregates
# MAGIC 4. **gold.reaction_metrics** — Per-defender reaction times
# MAGIC 5. **gold.play_analysis** — Fully denormalized table (for Power BI / Snowflake)

# COMMAND ----------

from pyspark.sql import functions as F, Window

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Gold Games Table

# COMMAND ----------

supp = spark.table("workspace.silver.supplementary_data")

games = (
    supp
    .select("game_id", "season", "week", "game_date",
            "home_team_abbr", "visitor_team_abbr")
    .dropDuplicates(["game_id"])
    .withColumn("_created_at", F.current_timestamp())
)

(
    games.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.gold.games")
)

print(f"workspace.gold.games: {games.count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Gold Plays Table

# COMMAND ----------

plays = (
    supp
    .select(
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
    )
    .dropDuplicates(["game_id", "play_id"])
    .withColumn("_created_at", F.current_timestamp())
)

(
    plays.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.gold.plays")
)

print(f"workspace.gold.plays: {plays.count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Gold Separation Metrics

# COMMAND ----------

sep = (
    spark.table("workspace.silver.separation_metrics")
    .drop("_processed_at")
    .withColumn("_created_at", F.current_timestamp())
)

(
    sep.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.gold.separation_metrics")
)

print(f"workspace.gold.separation_metrics: {sep.count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Gold Reaction Metrics

# COMMAND ----------

rxn = (
    spark.table("workspace.silver.reaction_metrics")
    .drop("_processed_at")
    .withColumn("_created_at", F.current_timestamp())
)

(
    rxn.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.gold.reaction_metrics")
)

print(f"workspace.gold.reaction_metrics: {rxn.count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Gold Play Analysis (Denormalized)
# MAGIC
# MAGIC Single wide table joining all dimensions — ready for Snowflake and Power BI.
# MAGIC Uses the nearest defender per play (lowest avg_distance_to_receiver).

# COMMAND ----------

# Nearest defender per play using window function
nearest_window = Window.partitionBy("game_id", "play_id").orderBy("avg_distance_to_receiver")

nearest_defender = (
    spark.table("workspace.gold.reaction_metrics")
    .filter(F.col("avg_distance_to_receiver").isNotNull())
    .withColumn("rn", F.row_number().over(nearest_window))
    .filter(F.col("rn") == 1)
    .select(
        "game_id", "play_id",
        F.col("defender_name").alias("nearest_defender"),
        F.col("reaction_time").alias("nearest_reaction_time"),
        F.col("baseline_speed").alias("nearest_baseline_speed")
    )
)

# COMMAND ----------

# Build denormalized table
# Drop _created_at to avoid column collision when joining multiple gold tables
g = spark.table("workspace.gold.games").drop("_created_at")
p = spark.table("workspace.gold.plays").drop("_created_at")
s = spark.table("workspace.gold.separation_metrics").drop("_created_at")

play_analysis = (
    p
    .join(g, on="game_id", how="inner")
    .join(s, on=["game_id", "play_id"], how="left")
    .join(nearest_defender, on=["game_id", "play_id"], how="left")
    # Computed field: yards to endzone
    .withColumn(
        "yards_to_endzone",
        F.when(F.col("yardline_side") == F.col("possession_team"),
               100 - F.col("yardline_number"))
        .otherwise(F.col("yardline_number"))
    )
    # Field zone classification
    .withColumn(
        "field_zone",
        F.when(F.col("yards_to_endzone") <= 20, "Red Zone")
        .when(F.col("yards_to_endzone") <= 50, "Midfield")
        .otherwise("Own Territory")
    )
    # Completion flag
    .withColumn("is_complete", F.when(F.col("pass_result") == "C", 1).otherwise(0))
    # Readable pass outcome
    .withColumn(
        "pass_outcome",
        F.when(F.col("pass_result") == "C",  "Complete")
        .when(F.col("pass_result") == "I",  "Incomplete")
        .when(F.col("pass_result") == "IN", "Interception")
        .otherwise(F.col("pass_result"))
    )
    .withColumn("_created_at", F.current_timestamp())
)

(
    play_analysis.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.gold.play_analysis")
)

print(f"workspace.gold.play_analysis: {play_analysis.count():,} rows")
print(f"Columns: {len(play_analysis.columns)}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Validation

# COMMAND ----------

pa = spark.table("workspace.gold.play_analysis")
total = pa.count()
complete = pa.filter(F.col("is_complete") == 1).count()
print(f"Total plays:       {total:,}")
print(f"Completions:       {complete:,}")
print(f"Completion rate:   {complete/total*100:.1f}%  (expected ~68%)")

# COMMAND ----------

# Field zone distribution
print("Field zone breakdown:")
pa.groupBy("field_zone").count().orderBy(F.desc("count")).show()

# COMMAND ----------

# Route effectiveness
print("Top 10 routes by completion rate:")
(
    pa.groupBy("route_of_targeted_receiver")
    .agg(
        F.round(F.avg("is_complete") * 100, 1).alias("completion_pct"),
        F.count("*").alias("plays")
    )
    .filter(F.col("plays") >= 50)
    .orderBy(F.desc("completion_pct"))
    .show(10)
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Connect Power BI to Databricks
# MAGIC
# MAGIC Gold tables are ready in `workspace.gold.*`
# MAGIC DBFS export is disabled on Free Edition — connect Power BI directly instead.
# MAGIC
# MAGIC ### Connection details for Power BI:
# MAGIC 1. In Power BI Desktop: **Get Data** → **Databricks**
# MAGIC 2. **Server hostname**: copy from Databricks → SQL Warehouses → your warehouse → Connection details
# MAGIC 3. **HTTP path**: copy from the same Connection details page
# MAGIC 4. **Catalog**: `workspace`
# MAGIC 5. **Schema**: `gold`
# MAGIC 6. **Table**: `play_analysis`

# COMMAND ----------

# Print connection info summary
print("=" * 60)
print("GOLD LAYER COMPLETE - Ready for Power BI")
print("=" * 60)
for t in ["workspace.gold.games", "workspace.gold.plays",
          "workspace.gold.separation_metrics",
          "workspace.gold.reaction_metrics",
          "workspace.gold.play_analysis"]:
    print(f"{t}: {spark.table(t).count():,} rows")

print("\nTo connect Power BI:")
print("  Get Data → Databricks → enter Server hostname + HTTP path")
print("  Catalog: workspace | Schema: gold | Table: play_analysis")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold Layer Summary
# MAGIC
# MAGIC | Table | Description |
# MAGIC |-------|-------------|
# MAGIC | `workspace.gold.games` | One row per game |
# MAGIC | `workspace.gold.plays` | One row per play with full context |
# MAGIC | `workspace.gold.separation_metrics` | Play-level separation aggregates |
# MAGIC | `workspace.gold.reaction_metrics` | Per-defender reaction times |
# MAGIC | `workspace.gold.play_analysis` | Fully denormalized — connect Power BI here |
# MAGIC
# MAGIC **Connect Power BI**: Get Data → Databricks → Server hostname + HTTP path from SQL Warehouses page
