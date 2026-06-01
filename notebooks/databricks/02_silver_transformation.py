# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Silver Layer: Data Cleansing & Validation
# MAGIC **NFL Pass Analytics Pipeline - Medallion Architecture**
# MAGIC
# MAGIC This notebook transforms Bronze raw tables into Silver clean tables:
# MAGIC - Standardise column types
# MAGIC - Remove nulls and invalid records
# MAGIC - Add derived/computed columns
# MAGIC - Run data quality checks
# MAGIC
# MAGIC Silver = standardised, cleansed, analytics-ready data.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import IntegerType, DoubleType, StringType

# Allow invalid casts to return NULL instead of throwing errors
# (NFL data uses 'NA' strings for missing numeric values)
spark.conf.set("spark.sql.ansi.enabled", "false")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Silver Supplementary Data (Games + Plays)

# COMMAND ----------

supp = spark.table("workspace.bronze.supplementary_data")

# Cast columns to correct types and drop Bronze metadata columns
silver_supp = (
    supp
    .drop("_ingested_at", "_source_table", "_layer")
    .withColumn("game_id",   F.col("game_id").cast(IntegerType()))
    .withColumn("play_id",   F.col("play_id").cast(IntegerType()))
    .withColumn("quarter",   F.col("quarter").cast(IntegerType()))
    .withColumn("down",      F.col("down").cast(IntegerType()))
    .withColumn("yards_to_go",    F.col("yards_to_go").cast(IntegerType()))
    .withColumn("yardline_number",F.col("yardline_number").cast(IntegerType()))
    .withColumn("defenders_in_the_box", F.col("defenders_in_the_box").cast(IntegerType()))
    .withColumn("yards_gained",         F.col("yards_gained").cast(IntegerType()))
    .withColumn("expected_points_added",F.col("expected_points_added").cast(DoubleType()))
    .withColumn("dropback_distance",    F.col("dropback_distance").cast(DoubleType()))
    .withColumn("pre_snap_home_score",  F.col("pre_snap_home_score").cast(IntegerType()))
    .withColumn("pre_snap_visitor_score", F.col("pre_snap_visitor_score").cast(IntegerType()))
    # Standardise pass_result to uppercase
    .withColumn("pass_result", F.upper(F.trim(F.col("pass_result"))))
    # Standardise play_action to Yes/No (handles "True", "1", "NA", nulls)
    .withColumn("play_action",
        F.when(F.upper(F.trim(F.col("play_action"))).isin("TRUE", "1", "YES"), "Yes")
         .otherwise("No"))
    # Add processed timestamp
    .withColumn("_processed_at", F.current_timestamp())
    # Drop duplicates on primary key
    .dropDuplicates(["game_id", "play_id"])
    # Drop rows where core keys are null
    .filter(F.col("game_id").isNotNull() & F.col("play_id").isNotNull())
)

print(f"Silver supplementary: {silver_supp.count():,} rows")

# COMMAND ----------

(
    silver_supp.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.silver.supplementary_data")
)

print("workspace.silver.supplementary_data created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Silver Separation Metrics

# COMMAND ----------

sep = spark.table("workspace.bronze.separation_metrics")

silver_sep = (
    sep
    .drop("_ingested_at", "_source_table", "_layer")
    .withColumn("game_id",        F.col("game_id").cast(IntegerType()))
    .withColumn("play_id",        F.col("play_id").cast(IntegerType()))
    .withColumn("avg_separation", F.col("avg_separation").cast(DoubleType()))
    .withColumn("min_separation", F.col("min_separation").cast(DoubleType()))
    .withColumn("max_separation", F.col("max_separation").cast(DoubleType()))
    .withColumn("avg_2nd_defender", F.col("avg_2nd_defender").cast(DoubleType()))
    # Remove physically impossible values (separation can't be negative)
    .filter(F.col("avg_separation") >= 0)
    # Remove extreme outliers (> 30 yards is not meaningful)
    .filter(F.col("avg_separation") <= 30)
    .dropDuplicates(["game_id", "play_id"])
    .filter(F.col("game_id").isNotNull() & F.col("play_id").isNotNull())
    .withColumn("_processed_at", F.current_timestamp())
)

print(f"Silver separation: {silver_sep.count():,} rows")

# Data quality summary
silver_sep.select(
    F.min("avg_separation").alias("min"),
    F.avg("avg_separation").alias("avg"),
    F.max("avg_separation").alias("max"),
    F.stddev("avg_separation").alias("stddev")
).show()

# COMMAND ----------

(
    silver_sep.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.silver.separation_metrics")
)

print("workspace.silver.separation_metrics created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Silver Reaction Time Metrics

# COMMAND ----------

rxn = spark.table("workspace.bronze.reaction_metrics")

# Rename column if CSV header had a space instead of underscore
if "baseline speed" in rxn.columns:
    rxn = rxn.withColumnRenamed("baseline speed", "baseline_speed")

silver_rxn = (
    rxn
    .drop("_ingested_at", "_source_table", "_layer")
    .withColumn("game_id",       F.col("game_id").cast(IntegerType()))
    .withColumn("play_id",       F.col("play_id").cast(IntegerType()))
    .withColumn("defender_id",   F.col("defender_id").cast(IntegerType()))
    .withColumn("baseline_speed",F.col("baseline_speed").cast(DoubleType()))
    .withColumn("reaction_frame",F.col("reaction_frame").cast(IntegerType()))
    .withColumn("reaction_time", F.col("reaction_time").cast(DoubleType()))
    .withColumn("avg_distance_to_receiver", F.col("avg_distance_to_receiver").cast(DoubleType()))
    # Remove negative or zero reaction times
    .filter(F.col("reaction_time") > 0)
    # Remove reaction times > 10 seconds (physically impossible in NFL play)
    .filter(F.col("reaction_time") <= 10)
    .filter(F.col("game_id").isNotNull() & F.col("play_id").isNotNull())
    .withColumn("_processed_at", F.current_timestamp())
)

print(f"Silver reaction: {silver_rxn.count():,} rows")

# Reaction time distribution check - should NOT be clustered at 0.1s
print("Reaction time distribution (top 10 buckets):")
silver_rxn.groupBy(F.round("reaction_time", 1).alias("rt_bucket")) \
    .count() \
    .orderBy(F.desc("count")) \
    .show(10)

# COMMAND ----------

(
    silver_rxn.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.silver.reaction_metrics")
)

print("workspace.silver.reaction_metrics created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Data Quality Report

# COMMAND ----------

print("=" * 60)
print("SILVER LAYER - DATA QUALITY REPORT")
print("=" * 60)

# Supplementary data checks
s = spark.table("workspace.silver.supplementary_data")
total = s.count()
print(f"\nSupplementary Data: {total:,} rows")
print(f"  Null pass_result:    {s.filter(F.col('pass_result').isNull()).count()}")
print(f"  Null yards_gained:   {s.filter(F.col('yards_gained').isNull()).count()}")
print(f"  Pass result counts:")
s.groupBy("pass_result").count().orderBy(F.desc("count")).show()

# Separation checks
sep = spark.table("workspace.silver.separation_metrics")
print(f"Separation Metrics: {sep.count():,} rows")
print(f"  Null avg_separation: {sep.filter(F.col('avg_separation').isNull()).count()}")

# Reaction checks
rxn = spark.table("workspace.silver.reaction_metrics")
print(f"Reaction Metrics: {rxn.count():,} rows")
print(f"  Null reaction_time:  {rxn.filter(F.col('reaction_time').isNull()).count()}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Silver Layer Complete
# MAGIC
# MAGIC | Table | Description |
# MAGIC |-------|-------------|
# MAGIC | `workspace.silver.supplementary_data` | Cleaned game & play metadata, typed columns |
# MAGIC | `workspace.silver.separation_metrics` | Validated separation metrics, outliers removed |
# MAGIC | `workspace.silver.reaction_metrics` | Valid reaction times only (0 < rt <= 10s) |
# MAGIC
# MAGIC **Next**: Run `03_gold_aggregation` to create the final analytics tables.
