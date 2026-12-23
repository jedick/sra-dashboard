# Databricks notebook source
# MAGIC %sql
# MAGIC
# MAGIC USE CATALOG sra_dashboard;
# MAGIC -- Not required; `default` is the default schema
# MAGIC -- USE SCHEMA default;
# MAGIC
# MAGIC CREATE OR REPLACE MATERIALIZED VIEW gold_counts
# MAGIC AS
# MAGIC WITH snapshot AS (
# MAGIC     SELECT CAST(MAX(releasedate) AS DATE) AS snapshot_date
# MAGIC     FROM bronze
# MAGIC ),
# MAGIC date_ranges AS (
# MAGIC     -- Each range includes releases AFTER start_after, up to and including snapshot_date
# MAGIC     SELECT
# MAGIC         snapshot_date,
# MAGIC         -- Store a sort key for ordering the field values in the dashboard
# MAGIC         stack(5,
# MAGIC             1, 'Last day',   date_sub(snapshot_date, 1),
# MAGIC             2, 'Last week',  date_sub(snapshot_date, 7),
# MAGIC             3, 'Last month', add_months(snapshot_date, -1),
# MAGIC             4, 'Last year',  add_months(snapshot_date, -12),
# MAGIC             5, 'All time',   CAST(NULL AS DATE)  -- no lower bound
# MAGIC         ) AS (sort_order, date_range, start_after)
# MAGIC     FROM snapshot
# MAGIC )
# MAGIC SELECT
# MAGIC     r.sort_order,
# MAGIC     r.date_range,
# MAGIC     r.snapshot_date,
# MAGIC     COUNT(*) AS accessions,
# MAGIC     COUNT(DISTINCT b.biosample) AS biosamples,
# MAGIC     COUNT(DISTINCT b.bioproject) AS bioprojects,
# MAGIC     COUNT(DISTINCT b.organism) AS organisms,
# MAGIC     COUNT(DISTINCT b.center_name) AS centers,
# MAGIC     COUNT(DISTINCT b.geo_loc_name_country_calc) AS countries,
# MAGIC     COUNT(DISTINCT b.instrument) AS instruments,
# MAGIC     COUNT(DISTINCT b.assay_type) AS assay_types,
# MAGIC     COUNT(DISTINCT b.platform) AS platforms
# MAGIC FROM bronze AS b
# MAGIC JOIN date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR CAST(b.releasedate AS DATE) > r.start_after
# MAGIC GROUP BY r.sort_order, r.date_range, r.snapshot_date;