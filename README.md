# SRA Dashboard

Visualize number of accessions in the NCBI [Sequence Read Archive](https://trace.ncbi.nlm.nih.gov/sra/)
grouped by country or center name and broken down by assay type and instrument.

This repo provides data scripts, analysis notebooks, and dashboard code ready to load into Databricks.
The code was developed using [Databricks Free Edition](https://www.databricks.com/learn/free-edition).

## Setup 

### Data

- Download SRA metadata snapshot (Parquet files) to your local machine using `scripts/download_from_S3.py`
- Create a catalog (`sra_dashboard`) on Databricks
- Create a volume (`sra_metadata`) in the default schema of the `sra_dashboard` catalog
- Upload the Parquet files to the `sra_metadata` volume

### Workspace

- Create a workspace (`SRA Dashboard`) on Databricks
- Upload all files in `notebooks` to the workspace

### Analysis

All analysis takes place on Databricks.

- Run `sra_explore.py` to show the schema and first few rows of the Parquet files
- Run `sra_bronze.py` to ingests the Parquet files and create the bronze table

### Visualization

- Create a new dashboard on Databricks using `dashboard/SRA-Dashboard.lvdash.json`

## Links

[SRA page on AWS Registry of Open Data](https://registry.opendata.aws/ncbi-sra/)
