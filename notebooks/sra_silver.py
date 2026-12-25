# Databricks notebook source
# DBTITLE 1,Cell 1
# Replace infrequent values for geo_loc_name_country_calc, instrument, and assay_type with "Other". 
# For center_name, subdivide infrequent values into "Other University", "Other Institute", and "Other (Misc)".
# For each of these columns, keep the 50 most-frequent values (including NULLs) as-is.
# NULLs are counted like any other value and left in the result if they are among the 50 most-frequent values.
# Start with the bronze table (workspace.sra_dashboard.bronze) and save the result to workspace.sra_dashboard.silver.

from pyspark.sql import functions as F

BRONZE_TABLE = "workspace.sra_dashboard.bronze"
SILVER_TABLE = "workspace.sra_dashboard.silver"
COLUMNS_TO_GROUP = [
    "center_name",
    "geo_loc_name_country_calc",
    "instrument",
    "assay_type",
]
TOP_N = 50

bronze_df = spark.table(BRONZE_TABLE)

replacement_columns = {}
for col_name in COLUMNS_TO_GROUP:
    # Count occurrences of every distinct value, NULLs included, and keep the top 50.
    # The counts run on a narrow projection of just this column, so each pass reads
    # only that column instead of the full wide bronze table.
    value_counts_src = bronze_df.select(col_name)
    # The original assay_type data contains the literal value "OTHER" (uppercase);
    # exclude it from the counting so it does not take up one of the top-50 slots.
    if col_name == "assay_type":
        value_counts_src = value_counts_src.where(
            F.col(col_name).isNull() | (F.col(col_name) != "OTHER")
        )
    top_rows = (
        value_counts_src
        .groupBy(col_name)
        .count()
        .orderBy(F.desc("count"), F.asc(col_name))
        .limit(TOP_N)
        .collect()
    )
    top_values = {row[col_name] for row in top_rows}
    null_is_frequent = None in top_values
    top_non_null = [v for v in top_values if v is not None]

    # Keep values that are among the top 50 (including NULL when it is frequent);
    # replace everything else - NULLs included - with "Other".
    keep_value = F.col(col_name).isin(top_non_null) if top_non_null else F.lit(False)
    if null_is_frequent:
        keep_value = keep_value | F.col(col_name).isNull()

    # Keep top-50 values; subdivide the rest of center_name's "Other" group by
    # substring match on the original value into university / institute / misc.
    keep_expr = F.when(keep_value, F.col(col_name))
    if col_name == "center_name":
        replacement_columns[col_name] = (
            keep_expr
            .when(F.lower(F.col(col_name)).contains("universit"), F.lit("Other University"))
            .when(F.lower(F.col(col_name)).contains("institut"), F.lit("Other Institute"))
            .otherwise(F.lit("Other (Misc)"))
        )
    else:
        # assay_type's literal "OTHER" values are excluded from the top 50 above,
        # so they naturally fall through to this branch and become "Other".
        replacement_columns[col_name] = keep_expr.otherwise(F.lit("Other"))

# Apply all column replacements in a single pass instead of chaining withColumn().
silver_df = bronze_df.withColumns(replacement_columns)

silver_df.write.mode("overwrite").saveAsTable(SILVER_TABLE)
