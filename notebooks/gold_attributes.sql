-- Databricks notebook source
USE CATALOG workspace;
USE SCHEMA sra_dashboard;

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC SELECT *
-- MAGIC FROM bronze
-- MAGIC LIMIT 10;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ### Historical query
-- MAGIC
-- MAGIC Count accessions per attribute key per bioproject.
-- MAGIC Left here to record history of query optimization.
-- MAGIC
-- MAGIC #### Genie code generation (first iteration)
-- MAGIC
-- MAGIC `attribute_counts` explodes the attributes array of structs, then counts distinct accessions per (bioproject, key).
-- MAGIC Counting DISTINCT acc means a key duplicated within one accession (like primary_search) contributes just 1, while the same key on different accessions accumulates.
-- MAGIC
-- MAGIC `accession_totals` counts all distinct accessions per bioproject, labeled with the attribute name `accession`.
-- MAGIC
-- MAGIC Accessions with empty or NULL `attributes` arrays are silently dropped by explode, so they only appear in the `accession` row.
-- MAGIC
-- MAGIC #### Genie analysis after running the query
-- MAGIC
-- MAGIC The bottleneck is the two `COUNT(DISTINCT acc)` aggregates: after the attributes array is exploded (1.23 billion rows), the shuffle stage had to move about 30 GB across roughly 741 million intermediate rows, spilling to disk in both branches. I verified acc is unique per row (46,055,050 rows = 46,055,050 distinct), so I can rewrite both counts without changing results. 

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC WITH attribute_counts AS (
-- MAGIC   SELECT bioproject, a.k AS attribute, COUNT(DISTINCT acc) AS count
-- MAGIC   FROM bronze
-- MAGIC   LATERAL VIEW explode(attributes) a_table AS a
-- MAGIC   GROUP BY bioproject, a.k
-- MAGIC ),
-- MAGIC accession_totals AS (
-- MAGIC   SELECT bioproject, 'accession' AS attribute, COUNT(DISTINCT acc) AS count
-- MAGIC   FROM bronze
-- MAGIC   GROUP BY bioproject
-- MAGIC )
-- MAGIC SELECT * FROM attribute_counts
-- MAGIC UNION ALL
-- MAGIC SELECT * FROM accession_totals;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC #### Query performance insights
-- MAGIC
-- MAGIC Genie used these performance insights to optimize your query. Changes may affect query results.
-- MAGIC
-- MAGIC - Data spill on the shuffle for the per-key aggregate. **Replaced `COUNT(DISTINCT acc)` with a plain row count after deduplicating repeated keys within each accession with `array_distinct`, so the shuffle now only carries tiny per-(bioproject, key) partial counts instead of hundreds of millions of rows.**
-- MAGIC - Data spill on the grouping aggregate for the accession totals. **Replaced `COUNT(DISTINCT acc)` with `COUNT(*)` there too, removing the distinct-count shuffle of that branch entirely.**
-- MAGIC
-- MAGIC The results are unchanged, not by assumption but by a check I ran first: `bronze` has exactly 46,055,050 rows and 46,055,050 distinct `acc` values, so counting rows equals counting distinct accessions. `array_distinct` on the extracted keys before exploding preserves your rule that a key duplicated within one accession (like `primary_search`) counts once while accumulating across accessions. I have not re-run the rewritten query, so the speedup itself is unmeasured - expect the dominant 5.3-minute shuffle stage to shrink dramatically since its output is now bounded by the number of distinct (bioproject, key) pairs rather than per-accession rows.
-- MAGIC

-- COMMAND ----------

-- MAGIC %skip
-- MAGIC CREATE OR REPLACE TABLE bioproject_attributes
-- MAGIC AS
-- MAGIC WITH attribute_counts AS (
-- MAGIC   -- acc is unique per row in bronze, so counting rows = counting distinct accessions;
-- MAGIC   -- array_distinct dedupes keys repeated within one accession (e.g. primary_search)
-- MAGIC   SELECT bioproject, k AS attribute, COUNT(*) AS count
-- MAGIC   FROM bronze
-- MAGIC   LATERAL VIEW explode(array_distinct(transform(attributes, a -> a.k))) a_table AS k
-- MAGIC   GROUP BY bioproject, k
-- MAGIC ),
-- MAGIC accession_totals AS (
-- MAGIC   SELECT bioproject, 'accession' AS attribute, COUNT(*) AS count
-- MAGIC   FROM bronze
-- MAGIC   GROUP BY bioproject
-- MAGIC )
-- MAGIC SELECT * FROM attribute_counts
-- MAGIC UNION ALL
-- MAGIC SELECT * FROM accession_totals;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ### Attribute exploder
-- MAGIC
-- MAGIC The current working query.
-- MAGIC Count number of accessions per attribute and bioproject, facted by assay type and country.

-- COMMAND ----------

CREATE OR REPLACE TABLE workspace.sra_dashboard.bioproject_attribute_facets
CLUSTER BY (attribute) AS
SELECT
  bioproject,
  k AS attribute,
  COALESCE(assay_type, 'unknown') AS assay_type,
  COALESCE(geo_loc_name_country_calc, 'unknown') AS country,
  COUNT(*) AS n_accessions
FROM workspace.sra_dashboard.bronze
LATERAL VIEW explode(array_distinct(transform(attributes, a -> lower(a.k)))) t AS k
WHERE bioproject IS NOT NULL
GROUP BY ALL