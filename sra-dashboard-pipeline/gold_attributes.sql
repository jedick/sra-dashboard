CREATE OR REFRESH MATERIALIZED VIEW bioproject_attribute_facets (
  CONSTRAINT has_attribute EXPECT (attribute IS NOT NULL)
)
CLUSTER BY (attribute)
AS SELECT
  bioproject,
  k AS attribute,
  COALESCE(assay_type, 'unknown') AS assay_type,
  COALESCE(geo_loc_name_country_calc, 'unknown') AS country,
  COUNT(*) AS n_accessions
FROM bronze
LATERAL VIEW explode(array_distinct(transform(attributes, a -> lower(a.k)))) t AS k
WHERE bioproject IS NOT NULL
GROUP BY ALL;