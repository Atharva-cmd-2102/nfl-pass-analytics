# Databricks notebook source
# MAGIC %md
# MAGIC # 01 - Bronze Layer: Raw Data Ingestion
# MAGIC **NFL Pass Analytics Pipeline - Medallion Architecture**
# MAGIC
# MAGIC This notebook ingests the uploaded raw tables into the Bronze layer of the Medallion Architecture.
# MAGIC Bronze = raw data preserved as-is, with added metadata for lineage tracking.
# MAGIC
# MAGIC ### Source Tables (uploaded via Data Ingestion)
# MAGIC | Table | Description |
# MAGIC |-------|-------------|
# MAGIC | `workspace.default.supplementary_data` | Game metadata, play context, team info |
# MAGIC | `workspace.default.all_weeks_separation` | Pre-computed receiver separation metrics |
# MAGIC | `workspace.default.all_weeks_reaction_time` | Pre-computed defender reaction times |

# COMMAND ----------

# MAGIC %md
# MAGIC ## Setup: Create Bronze, Silver, Gold Schemas

# COMMAND ----------

spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.bronze")
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.silver")
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.gold")
print("Schemas created: bronze, silver, gold")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Bronze Supplementary Data

# COMMAND ----------

from pyspark.sql import functions as F

# Read from uploaded table
supp_raw = spark.table("workspace.default.supplementary_data")
print(f"Supplementary data: {supp_raw.count():,} rows, {len(supp_raw.columns)} columns")

# Add Bronze metadata columns
supp_bronze = (
    supp_raw
    .withColumn("_ingested_at", F.current_timestamp())
    .withColumn("_source_table", F.lit("workspace.default.supplementary_data"))
    .withColumn("_layer", F.lit("bronze"))
)

# Write to Bronze Delta table
(
    supp_bronze.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.bronze.supplementary_data")
)

print("workspace.bronze.supplementary_data created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Bronze Separation Metrics

# COMMAND ----------

sep_raw = spark.table("workspace.default.all_weeks_separation")
print(f"Separation data: {sep_raw.count():,} rows, {len(sep_raw.columns)} columns")
sep_raw.printSchema()

# COMMAND ----------

sep_bronze = (
    sep_raw
    .withColumn("_ingested_at", F.current_timestamp())
    .withColumn("_source_table", F.lit("workspace.default.all_weeks_separation"))
    .withColumn("_layer", F.lit("bronze"))
)

(
    sep_bronze.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.bronze.separation_metrics")
)

print("workspace.bronze.separation_metrics created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Bronze Reaction Time Metrics

# COMMAND ----------

rxn_raw = spark.table("workspace.default.all_weeks_reaction_time")
print(f"Reaction time data: {rxn_raw.count():,} rows, {len(rxn_raw.columns)} columns")
rxn_raw.printSchema()

# COMMAND ----------

rxn_bronze = (
    rxn_raw
    .withColumn("_ingested_at", F.current_timestamp())
    .withColumn("_source_table", F.lit("workspace.default.all_weeks_reaction_time"))
    .withColumn("_layer", F.lit("bronze"))
)

(
    rxn_bronze.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("workspace.bronze.reaction_metrics")
)

print("workspace.bronze.reaction_metrics created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Validate Bronze Layer

# COMMAND ----------

tables = [
    "workspace.bronze.supplementary_data",
    "workspace.bronze.separation_metrics",
    "workspace.bronze.reaction_metrics"
]

print("=" * 50)
print("BRONZE LAYER SUMMARY")
print("=" * 50)
for t in tables:
    count = spark.table(t).count()
    print(f"{t}: {count:,} rows")

# COMMAND ----------

display(spark.table("workspace.bronze.supplementary_data").limit(5))

# COMMAND ----------

display(spark.table("workspace.bronze.separation_metrics").limit(5))

# COMMAND ----------

display(spark.table("workspace.bronze.reaction_metrics").limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bronze Layer Complete
# MAGIC
# MAGIC | Table | Rows (approx) |
# MAGIC |-------|--------------|
# MAGIC | `workspace.bronze.supplementary_data` | ~45,000 |
# MAGIC | `workspace.bronze.separation_metrics` | ~45,000 |
# MAGIC | `workspace.bronze.reaction_metrics` | ~200,000 |
# MAGIC
# MAGIC **Next**: Run `02_silver_transformation` to clean and validate the data.
