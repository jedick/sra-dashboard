# Databricks notebook source
# MAGIC %md
# MAGIC ## Setup gold schema

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC USE CATALOG sra_dashboard;
# MAGIC CREATE SCHEMA IF NOT EXISTS gold COMMENT 'aggregates for dashboards';
# MAGIC -- We use different schemas (bronze, silver, gold); let's be explicit about them in each query
# MAGIC --USE SCHEMA gold;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Define date ranges used in counters and bar charts

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW gold.date_ranges
# MAGIC AS
# MAGIC WITH snapshot AS (
# MAGIC     SELECT CAST(MAX(releasedate) AS DATE) AS snapshot_date
# MAGIC     FROM default.bronze
# MAGIC )
# MAGIC -- Each range includes releases AFTER start_after, up to and including snapshot_date
# MAGIC SELECT
# MAGIC     snapshot_date,
# MAGIC     stack(5,
# MAGIC         1, 'Last day',   date_sub(snapshot_date, 1),
# MAGIC         2, 'Last week',  date_sub(snapshot_date, 7),
# MAGIC         3, 'Last month', add_months(snapshot_date, -1),
# MAGIC         4, 'Last year',  add_months(snapshot_date, -12),
# MAGIC         5, 'All time',   CAST(NULL AS DATE)  -- no lower bound
# MAGIC     ) AS (sort_order, date_range, start_after)
# MAGIC FROM snapshot;

# COMMAND ----------



# COMMAND ----------

# MAGIC %md
# MAGIC ## Count values by date ranges
# MAGIC
# MAGIC This uses the bronze table so all unique values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` are counted.

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW gold.counts
# MAGIC AS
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
# MAGIC FROM default.bronze AS b
# MAGIC JOIN gold.date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR CAST(b.releasedate AS DATE) > r.start_after
# MAGIC GROUP BY r.sort_order, r.date_range, r.snapshot_date;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Count accessions by groupings and date ranges
# MAGIC
# MAGIC This uses the silver table with infrequent values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` renamed to "Other".

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW gold.accession_groups
# MAGIC AS
# MAGIC SELECT
# MAGIC     r.sort_order,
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
# MAGIC FROM default.silver AS s
# MAGIC JOIN gold.date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR CAST(s.releasedate AS DATE) > r.start_after
# MAGIC GROUP BY ALL;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Assign accessions to date ranges

# COMMAND ----------

# MAGIC %sql
# MAGIC
# MAGIC CREATE OR REPLACE VIEW sra_dashboard.gold.accessions_by_date_range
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
# MAGIC FROM sra_dashboard.default.silver AS s
# MAGIC JOIN sra_dashboard.gold.date_ranges AS r
# MAGIC     ON r.start_after IS NULL
# MAGIC     OR CAST(s.releasedate AS DATE) > r.start_after;