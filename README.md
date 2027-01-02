# SRA Dashboard

An interactive dashboard for NCBI [Sequence Read Archive](https://trace.ncbi.nlm.nih.gov/sra/) metadata.
It visualizes the number of accessions, biosamples, and bioprojects grouped by country or sequencing center and split by assay type or instrument.
You can filter results to the last day, week, month, year or all time and select one or more groups for focused counts.
[Click here](https://chnosz.net/sra-dashboard/) or on the image below to go to the live dashboard.

<a href="https://chnosz.net/sra-dashboard/"><img src="https://chnosz.net/sra-dashboard/img/screenshot_01.png" alt="SRA Dashboard screenshot"></a>

This repo provides data processing notebooks and dashboard code ready to load into Databricks.
The code was developed using [Databricks Free Edition](https://www.databricks.com/learn/free-edition).

## Setup 

### Workspace

- Create a workspace (`SRA Dashboard`) on Databricks
- Upload all files in `notebooks` to the workspace
- No separate data download step is needed; the bronze notebook ingests the SRA metadata directly from S3
- Manual workflow: Run the notebooks in this order: bronze, silver, gold
  - Do this once to confirm the setup is working, then create a scheduled job

### Create and schedule a Lakeflow job
- In **Jobs & Pipelines**, create a new job (`sra-dashboard-job`)
- Add a **Notebook** task (`bronze`) and select the path (`Workspace/SRA Dashboard/bronze`)
- Add an **If/else condition** task (`has_new_snapshot`) that depends on `bronze`
  - Add the condition `{{tasks.bronze.values.new_snapshot}} == true`
  - Leave **Run if dependencies** as all succeeded (the default) for this and the following tasks
- Add three more notebook tasks with the following additional settings:
  - `silver` and `gold_attributes`: **Depends on** the outcome of `has_new_snapshot` is true
  - `gold_accessions`: **Depends on** `silver`
- Under **Schedules & Triggers**, add a scheduled trigger to run job every day
- Under **Job details**, turn off performance optimization to reduce cost
- To try it out, click **Run now** then switch to the **Runs** tab to monitor execution
  - If no new snapshot is available, `silver` and `gold` will show as *Excluded* rather than *Failed* in the run graph

<img src="https://chnosz.net/sra-dashboard/img/sra-dashboard-job_v01.png" alt="SRA Dashboard job" width="90%">

### Declarative pipeline to replace the job (WIP)

- Source files are in `sra-dashboard-pipeline`
- Lakeflow job vs. declarative pipeline:
  - Similar total task time running on the same snapshot:
    94 min for the job and 100 min for the pipeline (both in performance-optimized mode)
  - The work shifted from writing `silver` (no longer stored) to the change-data-capture step in `bronze`
  - The pipeline wrote 0.2 GB vs. 28.5 GB
  - The pipeline removes the If/else task (now inferred from the code), but adds CDC logic to maintain
  - Adds a guard in the snapshot query to reject short and empty snapshots
  - Adds one data-quality expectation (non-null `attribute`)

#### Scheduling

- Upstream SRA metadata snapshots are refreshed daily at ca. 9-10 AM UTC
- Schedule `sra-dashboard-job` to run daily at 10:30 UTC
- [optional] Schedule dashboard dataset materialization to run daily at 11:00 UTC
  - In our tests, scheduled materialization has a small effect on dashboard performance
    and may make the *Refresh* button appear unresponsive (the *Updated at* time doesn't change after pressing the button).

### Dashboard

- Import `dashboard/Accession Counter.lvdash.json` and `dashboard/Attribute Explorer.lvdash.json` as new dashboards on Databricks
- In the Dashboard editor, update field names that are not exported in the `lvdash.json` files:
  - Country, Center, Assay, Instrument for Accession Counter
  - Item, Match, Country, Assay for Attribute Explorer
- After publishing the dashboard (see below), refresh it to show the last-pulled snapshot from the Lakeflow job

## Embed on external website

There are three steps to view the dashboard on an external website without logging in to Databricks.
First, configure Databricks to allow external embedding;
second, create an AWS Lambda function that generates access tokens;
third, create a web page that displays the dashboard with the Databricks embedding library.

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
   - Add environment variables with default encryption settings: `INSTANCE_URL`, `WORKSPACE_ID`, `DASHBOARD_ID`, `SERVICE_PRINCIPAL_ID`, `SERVICE_PRINCIPAL_SECRET`
   - Create Function URL
     - Under Configuration, create one with auth type NONE
     - In its CORS settings, allow origin https://example.org (replace with your own domain) and method GET
   - Concurrency: set reserved concurrency to something small like 5 to limit abuse of a public endpoint
   - Open the function URL in a browser. You should see {"token": "..."}
3. Anybody with the function URL can access it.
   You may wish to create an AWS CloudWatch alarm on the Lambda function invocations to alert about anomalous usage.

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
[Dashboard optimization and caching | Databricks](https://docs.databricks.com/aws/en/dashboards/caching) - How dashboard datasets are cached and refreshed
<br>
[Configure task dependencies | Databricks](https://docs.databricks.com/aws/en/jobs/run-if) - Run conditions for skipping tasks (marking them Excluded rather than Failed)
