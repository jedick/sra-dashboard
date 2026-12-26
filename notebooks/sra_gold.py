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
# MAGIC ## Assign accessions to date ranges (obsolete)
# MAGIC
# MAGIC We previously used this to feed the dashboard, but aggregating by bioproject (and dropping biosample counts) leads to a much smaller view.

# COMMAND ----------

# MAGIC %skip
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

# COMMAND ----------

# MAGIC %md
# MAGIC ## Count accessions by bioproject (and other grouping columns) and date range
# MAGIC
# MAGIC Most bioprojects have a single release date, country, center, assay type, and instrument, so this table is much smaller than the number of accessions.
# MAGIC We do *not* include biosample in the grouping because that would expand the table to nearly the accession-level grouping.

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE TABLE bioprojects_by_date_range
# MAGIC AS
# MAGIC SELECT
# MAGIC     r.date_range,
# MAGIC     r.snapshot_date,
# MAGIC     s.bioproject,
# MAGIC     s.releasedate,
# MAGIC     s.geo_loc_name_country_calc,
# MAGIC     s.center_name,
# MAGIC     s.assay_type,
# MAGIC     s.instrument,
# MAGIC     -- GROUP BY ALL does not include the following aggregates
# MAGIC     hll_sketch_agg(s.biosample, 14) AS biosample_sketch,
# MAGIC     COUNT(*) AS accessions
# MAGIC FROM silver AS s
# MAGIC JOIN date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR (CAST(s.releasedate AS DATE) > r.start_after
# MAGIC         AND CAST(s.releasedate AS DATE) <= r.snapshot_date)
# MAGIC GROUP BY ALL;

# COMMAND ----------

# MAGIC %md
# MAGIC Display number of rows, unique bioprojects, and total accessions for all time

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     COUNT(*) AS rows,
# MAGIC     COUNT(DISTINCT(bioproject)) AS bioprojects,
# MAGIC     SUM(accessions)
# MAGIC FROM bioprojects_by_date_range
# MAGIC WHERE date_range = "All time";
