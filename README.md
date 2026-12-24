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

## Embed on external website

There are three steps to view the dashboard on an external website without logging in to Databricks.
First, configure Databricks to allow external embedding: create a service principal, share the dashboard with it, and set the embedding policy.
Second, create an AWS Lambda function that generates access tokens for the dashboard. 
Third, upload to the web server an HTML page that requests a token from the function and displays the dashboard with the Databricks embedding library.

The detailed instructions below are for a dashboard viewer at https://example.org/sra-dashboard; replace this with your own domain.

<!-- Put a space before <details> to make ghostwriter format the lists correctly -->
 <details>

<summary>Embedded dashboard setup instructions</summary>

### Databricks

1. Create a service principal
   - Browse to Settings > Identity and access > Service principals > Manage > Add service principal
   - Choose a Service Principal Name, for example "Dashboard SP"
2. Create an OAuth secret
   - Edit service principal > Secrets > Generate secret
   - Add scopes: dashboards (Full access), settings (Read), sql (Full access)
   - Copy the Secret and Client ID (these are the `SERVICE_PRINCIPAL_SECRET` and `SERVICE_PRINCIPAL_ID` environment variables used below)
3. Publish dashboard and assign permissions to your service principal
   - Edit Dashboard > Publish > publish the with default settings
   - Edit Dashboard > Share > text search "Dashboard SP"
   - Change "Can Manage" to "Can Run", then click Add
   - Use "Copy link" to get instance URL, dashboard ID, and workspace ID (`https://<instance-url>/dashboardsv3/<dashboard-id>/published?o=<workspace-id>`)
4. Add approved domain
   - Settings > Workspace admin > Security > External access > Embed dashboards and Genie Agents
   - Add https://example.org to allowed domains

### AWS Lambda

1. Create Event Function
   - Runtime: Python 3.12
   - Paste in `embed/lambda_function.py` and deploy the function
2. Then configure it
   - Environment variables with default encryption settings: `INSTANCE_URL`, `WORKSPACE_ID`, `DASHBOARD_ID`, `SERVICE_PRINCIPAL_ID`, `SERVICE_PRINCIPAL_SECRET`
   - Create Function URL
     - Under Configuration, create one with auth type NONE
     - In its CORS settings, allow origin https://example.org (replace with your own domain) and method GET
   - Concurrency: set reserved concurrency to something small like 5 to limit abuse of a public endpoint
   - Open the function URL in a browser. You should see {"token": "..."}

### Website

1. Update the `TOKEN_URL` (Lambda function URL), `instanceUrl`, `workspaceId`, and `dashboardId` in `embed/index.html`
2. Upload `index.html` to the web server (https://example.org/sra-dashboard/index.html).

</details>

## Links

[NCBI SRA | AWS Registry of Open Data](https://registry.opendata.aws/ncbi-sra/) - S3 buckets for SRA data and metadata
<br>
[BioSample attributes | NCBI](https://www.ncbi.nlm.nih.gov/biosample/docs/attributes/) - List of more than 1000 recognized attributes from BioSample packages
<br>
[Basic dashboard embedding | Databricks](https://docs.databricks.com/aws/en/dashboards/share/embedding/basic) - Easy deployment, but requires Databricks login
<br>
[Dashboard embedding for external users | Databricks](https://docs.databricks.com/aws/en/dashboards/share/embedding/external-embed) - More complex setup, no Databricks login required
<br>
[Local metric views | Databricks](https://docs.databricks.com/aws/en/dashboards/manage/data-modeling/local-metric-views) - Data sources with flexible grouping and filtering, useful for dashboards
[HyperLogLog algorithm | Databricks](https://docs.databricks.com/aws/en/sql/language-manual/functions/hll_union_agg) - Uses the HyperLogLog algorithm to estimate number of distinct elements across multiple groups
