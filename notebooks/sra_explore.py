# Databricks notebook source
# MAGIC %md
# MAGIC ### Show schema inferred from Parquet files

# COMMAND ----------

SRC = "/Volumes/sra_dashboard/default/sra_metadata"
# Read the Parquet file into a DataFrame
df = spark.read.parquet(SRC)

# Print the schema
df.printSchema()

# COMMAND ----------

# Show first few rows
df.show()