# Databricks notebook source
# MAGIC %md
# MAGIC ### Ingest data to bronze table

# COMMAND ----------

# DBTITLE 1,Cell 2
# MAGIC %sql   
# MAGIC CREATE TABLE IF NOT EXISTS sra_dashboard.default.bronze
# MAGIC COMMENT 'Bronze table for SRA metadata' AS
# MAGIC SELECT *
# MAGIC FROM read_files(
# MAGIC     '/Volumes/sra_dashboard/default/sra_metadata/',
# MAGIC     format => 'parquet',
# MAGIC     -- This drops the _rescued_data column so that Photon can accelerate the scan
# MAGIC     -- Tasks total time: 11.78 m (was 19.41 s)
# MAGIC     -- Tasks time in Photon: 98 % (was 48 %)
# MAGIC     schemaEvolutionMode => 'none'
# MAGIC );

# COMMAND ----------

# MAGIC %md
# MAGIC ### Check run and source file counts

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT organism, count(*) AS runs, count(DISTINCT acc) AS distinct_acc
# MAGIC FROM sra_dashboard.default.bronze
# MAGIC GROUP BY organism ORDER BY runs DESC;