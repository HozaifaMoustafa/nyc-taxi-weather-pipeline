# Week 13 notes: the cloud, with Databricks

**What was done:** the raw files of July, August and September are in Databricks, uploaded by Airflow. Databricks counts exactly as many trips as our own database.
**Files:** `src/setup_databricks.py`, `sql/databricks_setup.sql`, `src/upload_raw.py`

## The ideas
- **Cloud.** Someone else's computers, rented by use. The gain: storage and power on demand, reachable from anywhere. The price: every request needs a key, and use can cost money.
- **Databricks.** One place for files, SQL, Spark and dashboards. We use the Free Edition: no bank card, a daily limit, and not for commercial work.
- **Catalog, schema, volume.** The address of data in Databricks. A catalog is the project (`taxi_weather`), a schema is a folder of tables (`raw`), a volume holds files (`files`).
- **Serverless warehouse.** The SQL engine. It sleeps when unused and wakes when asked, so nobody pays for waiting.
- **Same folders everywhere.** `yellow/year=2026/month=09/` is the same on the laptop and in the cloud. That was decided in Week 2, and it paid off now.

## Keys and permissions
- **Token.** A password for programs. It is never in the code or in git.
- **Least privilege.** A key should open only what the job needs. Ours opens the whole workspace, because Weeks 13 to 17 need files, SQL, Spark and dashboards. At a company, the pipeline would have its own account (a service principal) with fewer rights.
- **Expiry.** The token ends after 90 days. That limits the damage if it leaks, but the pipeline stops on that day unless it is replaced.

## What Google Cloud would have taught
The first plan was Google Cloud. The same ideas have other names there:
| Idea | Google Cloud | Databricks |
|---|---|---|
| Place for files | Bucket (Cloud Storage) | Volume |
| Who may do what | IAM roles | Grants in Unity Catalog |
| Account for a program | Service account | Service principal |
| SQL engine | BigQuery | SQL warehouse |
| Protection against cost | Budget alert | Daily limit in Free Edition |

A budget alert warns, it does not stop anything. In a paid cloud, set it on the first day.

## The leak in the log
Databricks' own library wrote signed upload links into our log. Such a link works without the token for a short time. Airflow keeps logs, so we silenced the library and added a test. Before sharing a log, look for keys in it.

## Three pieces of code to understand
1. `upload` in `src/upload_raw.py`: uploads, then asks how many bytes arrived.
2. `skip_on_exit_code=99` in the DAG: without Databricks, the step is skipped and the rest still runs.
3. `sql/databricks_setup.sql`: three lines, safe to run again.

The 10 questions are in the PDF: [`pdf/week-13.pdf`](pdf/week-13.pdf).
