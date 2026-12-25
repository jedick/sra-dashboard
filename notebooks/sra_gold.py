# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC ## Setup catalog and schema

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC USE CATALOG workspace;
# MAGIC -- All tables and views live in one schema
# MAGIC USE SCHEMA sra_dashboard;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Define date ranges used in counters and bar charts

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW date_ranges
# MAGIC AS
# MAGIC WITH snapshot AS (
# MAGIC     -- File names start with YYYYMMDD_HHMMSS
# MAGIC     SELECT MAX(to_date(
# MAGIC         regexp_extract(_source_file, '/([0-9]{8})_[^/]*$', 1), 'yyyyMMdd'
# MAGIC     )) AS snapshot_date
# MAGIC     FROM bronze
# MAGIC )
# MAGIC -- Each range includes releases AFTER start_after, up to and including snapshot_date
# MAGIC -- We go back 2 and 8 days for "Last day" and "Last week" to count at least 1 and 7 *full* days before the snapshot
# MAGIC SELECT
# MAGIC     snapshot_date,
# MAGIC     stack(5,
# MAGIC         'Last day',   date_sub(snapshot_date, 2),
# MAGIC         'Last week',  date_sub(snapshot_date, 8),
# MAGIC         'Last month', add_months(snapshot_date, -1),
# MAGIC         'Last year',  add_months(snapshot_date, -12),
# MAGIC         'All time',   CAST(NULL AS DATE)  -- no lower bound
# MAGIC     ) AS (date_range, start_after)
# MAGIC FROM snapshot;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Count values by date ranges
# MAGIC
# MAGIC This uses the bronze table so all unique values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` are counted.
# MAGIC Run this cell when needed to check the accuracy of values displayed in the dashboard.

# COMMAND ----------

# MAGIC %skip
# MAGIC %sql
# MAGIC
# MAGIC SELECT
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
# MAGIC     OR (CAST(b.releasedate AS DATE) > r.start_after
# MAGIC         AND CAST(b.releasedate AS DATE) <= r.snapshot_date)
# MAGIC GROUP BY r.date_range, r.snapshot_date;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Count accessions by groupings and date ranges
# MAGIC
# MAGIC This uses the silver table with infrequent values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` renamed to "Other".
# MAGIC
# MAGIC HLL sketches were used to estimate distinct counts from groups, but we now assign all accessions (instead of groups) to date ranges to display exact counts in the dashboard. Therefore, keep this cell skipped.

# COMMAND ----------

# MAGIC %skip
# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW accession_groups
# MAGIC AS
# MAGIC SELECT
# MAGIC     r.date_range,
# MAGIC     r.snapshot_date,
# MAGIC     s.geo_loc_name_country_calc,
# MAGIC     s.center_name,
# MAGIC     s.assay_type,
# MAGIC     s.instrument,
# MAGIC     COUNT(*) AS accessions,
# MAGIC     -- Summing distinct counts double-counts values that appear in more than one group
# MAGIC     --COUNT(DISTINCT s.biosample) AS biosamples,
# MAGIC     --COUNT(DISTINCT s.bioproject) AS bioprojects
# MAGIC     -- Mergeable distinct-count sketches; 14 is lgConfigK (higher is more accurate and larger)
# MAGIC     hll_sketch_agg(s.biosample, 14) AS biosample_sketch,
# MAGIC     hll_sketch_agg(s.bioproject, 14) AS bioproject_sketch
# MAGIC FROM silver AS s
# MAGIC JOIN date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR (CAST(s.releasedate AS DATE) > r.start_after
# MAGIC         AND CAST(s.releasedate AS DATE) <= r.snapshot_date)
# MAGIC GROUP BY ALL;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Assign accessions to date ranges

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW accessions_by_date_range
# MAGIC AS
# MAGIC -- One row per accession per date range that contains it: filter to ONE date_range when counting
# MAGIC SELECT
# MAGIC     r.date_range,
# MAGIC     r.snapshot_date,
# MAGIC     s.geo_loc_name_country_calc,
# MAGIC     s.center_name,
# MAGIC     s.assay_type,
# MAGIC     s.instrument,
# MAGIC     s.biosample,
# MAGIC     s.bioproject
# MAGIC FROM silver AS s
# MAGIC JOIN date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR (CAST(s.releasedate AS DATE) > r.start_after
# MAGIC         AND CAST(s.releasedate AS DATE) <= r.snapshot_date);
