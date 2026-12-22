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

# COMMAND ----------

# # Show the most frequent countries
# df.groupBy("geo_loc_name_country_calc").count().orderBy("count", ascending=False).show(10)
# # Show the most frequent platforms
# df.groupBy("platform").count().orderBy("count", ascending=False).show(10)
# Show the most frequent centers
df.groupBy("center_name").count().orderBy("count", ascending=False).show(1000, truncate=False)
# # Show the most frequent instruments
# df.groupBy("instrument").count().orderBy("count", ascending=False).show(10)

# COMMAND ----------

