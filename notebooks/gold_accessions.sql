-- Databricks notebook source
-- MAGIC %md
-- MAGIC ## Setup catalog and schema

-- COMMAND ----------

USE CATALOG workspace;
-- All tables and views live in one schema
USE SCHEMA sra_dashboard;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Count values by date ranges
-- MAGIC
-- MAGIC This uses the bronze table so all unique values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` are counted.
-- MAGIC Run this cell when needed to check the accuracy of values displayed in the dashboard.

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC
-- MAGIC SELECT
-- MAGIC     r.date_range,
-- MAGIC     r.snapshot_date,
-- MAGIC     COUNT(*) AS accessions,
-- MAGIC     COUNT(DISTINCT b.biosample) AS biosamples,
-- MAGIC     COUNT(DISTINCT b.bioproject) AS bioprojects,
-- MAGIC     COUNT(DISTINCT b.organism) AS organisms,
-- MAGIC     COUNT(DISTINCT b.center_name) AS centers,
-- MAGIC     COUNT(DISTINCT b.geo_loc_name_country_calc) AS countries,
-- MAGIC     COUNT(DISTINCT b.instrument) AS instruments,
-- MAGIC     COUNT(DISTINCT b.assay_type) AS assay_types,
-- MAGIC     COUNT(DISTINCT b.platform) AS platforms
-- MAGIC FROM bronze AS b
-- MAGIC JOIN date_ranges AS r
-- MAGIC     ON r.start_after IS NULL
-- MAGIC     OR (CAST(b.releasedate AS DATE) > r.start_after
-- MAGIC         AND CAST(b.releasedate AS DATE) <= r.snapshot_date)
-- MAGIC GROUP BY r.date_range, r.snapshot_date;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Assign accessions to date ranges (obsolete)
-- MAGIC
-- MAGIC This uses the silver table which has infrequent values of `center_name`, `geo_loc_name_country_calc`, `instrument`, and `assay_type` renamed to "Other".
-- MAGIC
-- MAGIC We previously used this to feed the dashboard, but including biosamples in the grouping leads to a table almost as large as the accession-level table.

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC
-- MAGIC CREATE OR REPLACE VIEW accessions_by_date_range
-- MAGIC AS
-- MAGIC -- One row per accession per date range that contains it: filter to ONE date_range when counting
-- MAGIC SELECT
-- MAGIC     r.date_range,
-- MAGIC     r.snapshot_date,
-- MAGIC     s.geo_loc_name_country_calc,
-- MAGIC     s.center_name,
-- MAGIC     s.assay_type,
-- MAGIC     s.instrument,
-- MAGIC     s.biosample,
-- MAGIC     s.bioproject
-- MAGIC FROM silver AS s
-- MAGIC JOIN date_ranges AS r
-- MAGIC     ON r.start_after IS NULL
-- MAGIC     OR (CAST(s.releasedate AS DATE) > r.start_after
-- MAGIC         AND CAST(s.releasedate AS DATE) <= r.snapshot_date);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Count accessions by bioproject (and other grouping columns) and date range
-- MAGIC
-- MAGIC Most bioprojects have a single release date, country, center, assay type, and instrument, so this table is much smaller than the number of accessions (or biosamples). We use an HLL sketch to estimate counts of biosamples from the groups.

-- COMMAND ----------

CREATE OR REPLACE TABLE bioprojects_by_date_range
AS
SELECT
    r.date_range,
    r.snapshot_date,
    s.bioproject,
    s.releasedate,
    s.geo_loc_name_country_calc,
    s.center_name,
    s.assay_type,
    s.instrument,
    -- GROUP BY ALL does not include the count or hll aggregates
    COUNT(*) AS accessions,
    -- Mergeable distinct-count sketches; 14 is lgConfigK (higher is more accurate and larger)
    hll_sketch_agg(s.biosample, 14) AS biosample_sketch,
    -- When this gold table was built
    current_timestamp() AS built_at
FROM silver AS s
JOIN date_ranges AS r
    ON r.start_after IS NULL
    OR (CAST(s.releasedate AS DATE) > r.start_after
        AND CAST(s.releasedate AS DATE) <= r.snapshot_date)
GROUP BY ALL;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC Display number of rows, unique bioprojects, and total accessions for all time

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC SELECT
-- MAGIC     COUNT(*) AS rows,
-- MAGIC     COUNT(DISTINCT(bioproject)) AS bioprojects,
-- MAGIC     SUM(accessions)
-- MAGIC FROM bioprojects_by_date_range
-- MAGIC WHERE date_range = "All time";
