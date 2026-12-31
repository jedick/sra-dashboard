# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC ### Test S3 access and explore data
# MAGIC
# MAGIC NOTE: Don't skip this cell.
# MAGIC Leave it active so runs show the example filename even on days when there is no new snapshot.
# MAGIC
# MAGIC The timestamp (UTC) in the upstream filename can help determine the best time to schedule the job.

# COMMAND ----------

# Test S3 access with dbutils.fs
SOURCE = "s3://sra-pub-metadata-us-east-1/sra/metadata/"

files = dbutils.fs.ls(SOURCE)
print(len(files), "files,", sum(f.size for f in files) / 1e9, "GB")

print("Example file:")
print(files[0].path)

# Listing can succeed when reading fails, so read some rows too
spark.read.parquet(SOURCE).select("acc", "organism").limit(5).show()

# COMMAND ----------

# MAGIC %skip
# MAGIC
# MAGIC # Show the schema inferred from the Parquet files
# MAGIC
# MAGIC # Read the Parquet file into a DataFrame
# MAGIC df = spark.read.parquet(SOURCE)
# MAGIC
# MAGIC # Print the schema
# MAGIC df.printSchema()

# COMMAND ----------

# MAGIC %skip
# MAGIC
# MAGIC # Show the first few rows
# MAGIC df.show()

# COMMAND ----------

# MAGIC %skip
# MAGIC
# MAGIC # # Show the most frequent countries
# MAGIC # df.groupBy("geo_loc_name_country_calc").count().orderBy("count", ascending=False).show(10)
# MAGIC # # Show the most frequent platforms
# MAGIC # df.groupBy("platform").count().orderBy("count", ascending=False).show(10)
# MAGIC # Show the most frequent centers
# MAGIC df.groupBy("center_name").count().orderBy("count", ascending=False).show(100, truncate=False)
# MAGIC # # Show the most frequent instruments
# MAGIC # df.groupBy("instrument").count().orderBy("count", ascending=False).show(10)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Ingest SRA metadata from S3 to the bronze table

# COMMAND ----------

import os
from pyspark.sql import functions as F

SOURCE = "s3://sra-pub-metadata-us-east-1/sra/metadata/"
SCHEMA = "workspace.sra_dashboard"
TABLE = f"{SCHEMA}.bronze"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")

# COMMAND ----------

# spark.read adds _rescued_data only if the rescuedDataColumn option is set, so we don't set it
df = spark.read.parquet(SOURCE)
assert "_rescued_data" not in df.columns
# Include a _source_file column to infer the snapshot date
df = df.withColumn("_source_file", F.col("_metadata.file_path"))

# COMMAND ----------

# Rebuild only when S3 has file names that bronze has not seen
available = {f.name for f in dbutils.fs.ls(SOURCE)}
loaded = set()
if spark.catalog.tableExists(TABLE):
    rows = spark.table(TABLE).select("_source_file").distinct().collect()
    loaded = {os.path.basename(r._source_file) for r in rows}

new_snapshot = bool(available - loaded)

if new_snapshot:
    # Downstream queries count rows as accessions, so acc must be unique and non-null.
    # Unity Catalog doesn't enforce UNIQUE or PRIMARY KEY, so check before overwriting.
    bad_acc = (
        df.groupBy("acc")
        .count()
        .filter(F.col("acc").isNull() | (F.col("count") > 1))
        .limit(5)
        # .collect() runs the lazy query. Without it, bad_acc is a DataFrame,
        # which is always truthy, so the error below would be raised even with no bad rows.
        .collect()
    )
    if bad_acc:
        examples = [(r["acc"], r["count"]) for r in bad_acc]
        raise ValueError(
            f"bronze not updated: null or duplicate acc, e.g. (acc, rows) = {examples}"
        )

    df.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(TABLE)
    spark.sql(f"COMMENT ON TABLE {TABLE} IS 'Bronze table for SRA metadata'")
else:
    print("No new snapshot")

# Read by the If/else task. Not reached if the check or the write above raises.
dbutils.jobs.taskValues.set(key="new_snapshot", value="true" if new_snapshot else "false")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Check run and source file counts

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT _source_file, count(*) AS runs, count(DISTINCT acc) AS distinct_acc
# MAGIC FROM workspace.sra_dashboard.bronze
# MAGIC GROUP BY _source_file ORDER BY _source_file;
