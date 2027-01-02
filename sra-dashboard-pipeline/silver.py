from pyspark import pipelines as dp
from pyspark.sql import Window
from pyspark.sql import functions as F

COLUMNS_TO_GROUP = ["center_name", "geo_loc_name_country_calc", "instrument", "assay_type"]
TOP_N = {"Last day": 50, "Last week": 50, "Last month": 50, "Last year": 50, "All time": 50}


@dp.materialized_view
def date_ranges():
    latest = (
        spark.read.table("snapshot_files")
        .withColumn(
            "snapshot_date",
            F.to_date(F.regexp_extract("path", r"/([0-9]{8})_[^/]*$", 1), "yyyyMMdd"),
        )
        .agg(F.max(F.struct("snapshot_date", "ingested_at")).alias("m"))
        .select("m.snapshot_date", F.col("m.ingested_at").alias("built_at"))
    )
    # Reading bronze makes this dataset wait for a successful bronze update
    size = spark.read.table("bronze").agg(F.count("*").alias("bronze_rows"))
    start_after = {
        "Last day": F.date_sub("snapshot_date", 2),
        "Last week": F.date_sub("snapshot_date", 8),
        "Last month": F.add_months("snapshot_date", -1),
        "Last year": F.add_months("snapshot_date", -12),
        "All time": F.lit(None).cast("date"),
    }
    ranges = [
        F.struct(F.lit(name).alias("date_range"), expr.alias("start_after"))
        for name, expr in start_after.items()
    ]
    return latest.crossJoin(size).select(
        "snapshot_date", "built_at", "bronze_rows", F.inline(F.array(*ranges))
    )


@dp.materialized_view(private=True)
def frequent_values():
    """Union over date ranges of the top-N values of each grouped column."""
    pairs = [F.struct(F.lit(c).alias("column_name"), F.col(c).alias("value"))
             for c in COLUMNS_TO_GROUP]
    daily = (
        spark.read.table("bronze")
        .select(F.to_date("releasedate").alias("release_day"), F.inline(F.array(*pairs)))
        # The literal assay_type "OTHER" must not take a top-N slot
        .where(~((F.col("column_name") == "assay_type") & F.col("value").eqNullSafe("OTHER")))
        .groupBy("column_name", "value", "release_day")
        .count()
    )
    in_range = F.col("start_after").isNull() | (
        (F.col("release_day") > F.col("start_after"))
        & (F.col("release_day") <= F.col("snapshot_date"))
    )
    top_n = F.create_map(*[F.lit(x) for item in TOP_N.items() for x in item])
    rank = Window.partitionBy("date_range", "column_name").orderBy(F.desc("n"), F.asc("value"))
    return (
        daily.join(F.broadcast(spark.read.table("date_ranges")), in_range)
        .groupBy("date_range", "column_name", "value")
        .agg(F.sum("count").alias("n"))
        .withColumn("rank", F.row_number().over(rank))
        .where(F.col("rank") <= top_n[F.col("date_range")])
        .select("column_name", "value")
        .distinct()
    )


@dp.temporary_view
def silver():
    df = spark.read.table("bronze").select(
        "bioproject", "biosample", "releasedate", *COLUMNS_TO_GROUP
    )
    frequent = spark.read.table("frequent_values")
    for c in COLUMNS_TO_GROUP:
        keep = frequent.where(F.col("column_name") == c).select(
            F.col("value").alias("_value"), F.lit(True).alias(f"_keep_{c}")
        )
        df = df.join(F.broadcast(keep), F.col(c).eqNullSafe(F.col("_value")), "left").drop("_value")

    replacements = {}
    for c in COLUMNS_TO_GROUP:
        kept = F.when(F.col(f"_keep_{c}"), F.col(c))
        if c == "center_name":
            replacements[c] = (
                kept.when(F.lower(c).contains("universit"), "Other University")
                .when(F.lower(c).contains("institut"), "Other Institute")
                .otherwise("Other (Misc)")
            )
        else:
            replacements[c] = kept.otherwise("Other")
    return df.withColumns(replacements).drop(*[f"_keep_{c}" for c in COLUMNS_TO_GROUP])