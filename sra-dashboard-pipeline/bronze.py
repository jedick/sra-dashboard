import re

from databricks.sdk.runtime import dbutils
from pyspark import pipelines as dp
from pyspark.sql import functions as F

SOURCE = "s3://sra-pub-metadata-us-east-1/sra/metadata/"
# Guard against reading a partial upload: the snapshot flow DELETES keys missing from the source
MIN_ROWS = 45_000_000


@dp.table
def snapshot_files():
    """One row per S3 file. ingested_at records when the pipeline first saw it."""
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "binaryFile")
        .load(SOURCE)
        .select("path", F.current_timestamp().alias("ingested_at"))
    )


def version_of(path):
    """File names start with YYYYMMDD_HHMMSS; return it as an integer."""
    m = re.search(r"/(\d{8})_(\d{6})_[^/]*$", path)
    return int(m.group(1) + m.group(2)) if m else None


def guard(df):
    """Return df unchanged; fail at execution time on an empty or short snapshot or a bad acc."""
    stats = df.groupBy("acc").count().agg(
        F.coalesce(F.sum("count"), F.lit(0)).alias("n_rows"),  # sum is NULL if df is empty
        F.max("count").alias("max_per_acc"),
        F.count_if(F.col("acc").isNull()).alias("null_keys"),
    )
    bad = (
        (F.col("n_rows") < MIN_ROWS)
        | (F.col("max_per_acc") > 1)
        | (F.col("null_keys") > 0)
    )
    error = F.raise_error(F.lit("snapshot rejected: empty, short, or bad acc"))
    # Yields no rows when the checks pass, and raises when they fail
    sentinel = (
        stats.where(F.when(bad, error.cast("boolean")).otherwise(F.lit(False)))
        .select([F.lit(None).cast(f.dataType).alias(f.name) for f in df.schema.fields])
    )
    return df.unionByName(sentinel)


def next_snapshot(last_version):
    version = max(v for f in dbutils.fs.ls(SOURCE) if (v := version_of(f.path)))
    if last_version is not None and version <= last_version:
        return None
    # Don't add a _source_file column; it would make every row look changed
    df = spark.read.parquet(SOURCE)
    return guard(df), version


dp.create_streaming_table(
    name="bronze",
    comment="Current SRA metadata snapshot, one row per acc",
    table_properties={
        "delta.enableRowTracking": "true",
        "delta.enableDeletionVectors": "true",
    },
)

dp.create_auto_cdc_from_snapshot_flow(
    target="bronze",
    source=next_snapshot,
    keys=["acc"],
    stored_as_scd_type=1,
)