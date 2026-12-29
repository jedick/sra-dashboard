# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC ## Setup
# MAGIC
# MAGIC To make the `silver` table, we replace infrequent values for `geo_loc_name_country_calc`, `center_name`, `instrument`, and `assay_type` with "Other". 
# MAGIC Values are counted as frequent if they occur above a top-n threshold in any date range used for the dashboard.

# COMMAND ----------

from pyspark.sql import Window
from pyspark.sql import functions as F

BRONZE_TABLE = "workspace.sra_dashboard.bronze"
SILVER_TABLE = "workspace.sra_dashboard.silver"
DATE_RANGES_TABLE = "workspace.sra_dashboard.date_ranges"
COLUMNS_TO_GROUP = [
    "center_name",
    "geo_loc_name_country_calc",
    "instrument",
    "assay_type",
]
# Number of most-frequent values (NULL counts as a value) that each date range contributes
# to the list of kept values. Adjust each range separately.
TOP_N = {
    "Last day": 50,
    "Last week": 50,
    "Last month": 50,
    "Last year": 50,
    "All time": 50,
}

# COMMAND ----------

# MAGIC %md
# MAGIC ## Define date ranges used for top-N filtering, counters and bar charts

# COMMAND ----------

# File names start with YYYYMMDD_HHMMSS
snapshot_df = spark.table(BRONZE_TABLE).agg(
    F.max(
        F.to_date(F.regexp_extract("_source_file", r"/([0-9]{8})_[^/]*$", 1), "yyyyMMdd")
    ).alias("snapshot_date")
)

# Each range includes releases AFTER start_after, up to and including snapshot_date.
# We go back 2 and 8 days for "Last day" and "Last week" to count at least 1 and 7 *full* days before the snapshot.
start_after_by_range = {
    "Last day": F.date_sub("snapshot_date", 2),
    "Last week": F.date_sub("snapshot_date", 8),
    "Last month": F.add_months("snapshot_date", -1),
    "Last year": F.add_months("snapshot_date", -12),
    "All time": F.lit(None).cast("date"),  # no date filter
}
if set(TOP_N) != set(start_after_by_range):
    raise ValueError("TOP_N and start_after_by_range must list the same date ranges")

range_structs = [
    F.struct(F.lit(name).alias("date_range"), start_after.alias("start_after"))
    for name, start_after in start_after_by_range.items()
]
date_ranges_df = snapshot_df.select("snapshot_date", F.inline(F.array(*range_structs)))

date_ranges_df.write.mode("overwrite").saveAsTable(DATE_RANGES_TABLE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Group infrequent values
# MAGIC
# MAGIC For each column, find the top-N most-frequent values in each date range (N from `TOP_N`), then
# MAGIC keep the union of those sets. The other values are replaced with "Other"
# MAGIC (`center_name`: "Other University", "Other Institute", or "Other (Misc)").
# MAGIC
# MAGIC - The union usually has more than N values.
# MAGIC - A range with fewer than N distinct values keeps all of them.
# MAGIC - NULL is counted like any other value and kept if it is in the top N of any range.
# MAGIC - Ties at the cutoff are broken alphabetically (NULL first).

# COMMAND ----------

bronze_df = spark.table(BRONZE_TABLE)
# Read back the saved table so that silver and the dashboard use the same dates
date_ranges_df = spark.table(DATE_RANGES_TABLE)

top_n_column = F.create_map(
    *[F.lit(x) for name, n in TOP_N.items() for x in (name, n)]
)[F.col("date_range")]

replacement_columns = {}
for col_name in COLUMNS_TO_GROUP:
    # Narrow projection, so each pass reads only two columns of the wide bronze table
    values_df = bronze_df.select(col_name, F.to_date("releasedate").alias("release_day"))
    # The original assay_type data contains the literal value "OTHER" (uppercase);
    # exclude it from the counting so it does not take up one of the top-N slots.
    if col_name == "assay_type":
        values_df = values_df.where(F.col(col_name).isNull() | (F.col(col_name) != "OTHER"))

    # One row per accession per date range that contains it (same condition as in gold)
    in_range = F.col("start_after").isNull() | (
        (F.col("release_day") > F.col("start_after"))
        & (F.col("release_day") <= F.col("snapshot_date"))
    )
    rank_window = Window.partitionBy("date_range").orderBy(F.desc("count"), F.asc(col_name))
    top_rows = (
        values_df
        .join(F.broadcast(date_ranges_df), on=in_range)
        .groupBy("date_range", col_name)
        .count()
        .withColumn("rank", F.row_number().over(rank_window))
        .where(F.col("rank") <= top_n_column)
        .select(col_name)
        .distinct()  # union of the per-range top-N sets
        .collect()
    )
    top_values = {row[col_name] for row in top_rows}
    null_is_frequent = None in top_values
    top_non_null = sorted(v for v in top_values if v is not None)
    print(f"{col_name}: keeping {len(top_values)} values")

    # Keep values in the union (including NULL when it is frequent);
    # replace everything else, NULLs included.
    keep_value = F.col(col_name).isin(top_non_null) if top_non_null else F.lit(False)
    if null_is_frequent:
        keep_value = keep_value | F.col(col_name).isNull()

    keep_expr = F.when(keep_value, F.col(col_name))
    if col_name == "center_name":
        # Subdivide the rest by substring match on the original value
        replacement_columns[col_name] = (
            keep_expr
            .when(F.lower(F.col(col_name)).contains("universit"), F.lit("Other University"))
            .when(F.lower(F.col(col_name)).contains("institut"), F.lit("Other Institute"))
            .otherwise(F.lit("Other (Misc)"))
        )
    else:
        # assay_type's literal "OTHER" values are never in the union,
        # so they fall through to this branch and become "Other".
        replacement_columns[col_name] = keep_expr.otherwise(F.lit("Other"))

# Apply all column replacements in a single pass instead of chaining withColumn()
silver_df = bronze_df.withColumns(replacement_columns)

silver_df.write.mode("overwrite").saveAsTable(SILVER_TABLE)
