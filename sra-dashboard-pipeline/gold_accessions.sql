CREATE OR REFRESH MATERIALIZED VIEW bioprojects_by_date_range
AS SELECT
  r.date_range,
  s.bioproject,
  s.geo_loc_name_country_calc,
  s.center_name,
  s.assay_type,
  s.instrument,
  COUNT(*) AS accessions,
  hll_sketch_agg(s.biosample, 14) AS biosample_sketch
FROM silver AS s
JOIN date_ranges AS r
  ON r.start_after IS NULL
  OR (CAST(s.releasedate AS DATE) > r.start_after
      AND CAST(s.releasedate AS DATE) <= r.snapshot_date)
GROUP BY ALL;