"""Monthly pipeline: download trips and weather, load and check them, build the star schema.

Airflow only decides what runs, when, and what to do after a failure. The work is done
by the scripts of this project, which also run without Airflow.

TLC publishes a month two to three months late, so the run of 15 December handles September.
To run any month by hand, trigger the DAG with the parameter month, for example 2026-09.
"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

from alerts import build_issue, send_issue

PUBLISHED_AFTER_MONTHS = 3
PYTHON = "/home/airflow/pipeline/bin/python"
DBT_BUILD = "/home/airflow/pipeline/bin/dbt build --project-dir dbt --profiles-dir dbt"

# ${DATA_MONTH%-*} is the year and ${DATA_MONTH#*-} the month.
YEAR = '"${DATA_MONTH%-*}"'
MONTH = '"${DATA_MONTH#*-}"'

# Other people's servers can say no for a whole day (the weather API has a daily limit).
# A monthly job has time: wait 1, 2, 4, 8 and 16 hours.
PATIENT = {"retries": 5, "retry_delay": timedelta(hours=1)}


def data_month(dag_run, params):
    """The month of data this run handles, as YYYY-MM."""
    if params.get("month"):
        return params["month"]
    run_date = pendulum.instance(dag_run.logical_date or dag_run.run_after)
    return run_date.subtract(months=PUBLISHED_AFTER_MONTHS).format("YYYY-MM")


def alert(context):
    """Runs when a task has failed and has no retries left."""
    month = data_month(context["dag_run"], context["params"])
    send_issue(build_issue(context["ti"].task_id, month, context["run_id"]))


with DAG(
    dag_id="taxi_weather_monthly",
    doc_md=__doc__,
    schedule="0 6 15 * *",  # 06:00 on the 15th of every month
    start_date=pendulum.datetime(2026, 1, 1, tz="America/New_York"),
    catchup=False,  # old months are loaded with a backfill, on purpose and not by surprise
    max_active_runs=3,  # a month that waits for its files does not hold up the others
    params={"month": Param(None, type=["null", "string"], pattern=r"^\d{4}-(0[1-9]|1[0-2])$")},
    user_defined_macros={"data_month": data_month},
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "retry_exponential_backoff": True,  # 5, 10, 20 minutes
        "execution_timeout": timedelta(hours=1),
        "cwd": "/opt/project",
        "append_env": True,
        "env": {
            "DATA_MONTH": "{{ data_month(dag_run, params) }}",
            # alerts.py reads the results from here. Every task has its own folder.
            "DBT_TARGET_PATH": "/tmp/dbt/{{ data_month(dag_run, params) }}/{{ task.task_id }}",
        },
        "on_failure_callback": alert,
    },
    tags=["taxi", "weather"],
) as dag:
    download_trips = BashOperator(
        task_id="download_trips",
        bash_command=f"bash scripts/download.sh {YEAR} {MONTH}",
        **PATIENT,
    )
    extract_weather = BashOperator(
        task_id="extract_weather",
        bash_command=f"{PYTHON} src/extract_weather.py --year {YEAR} --month {MONTH}",
        **PATIENT,
    )
    # The raw files also go to the cloud. Exit code 99 means Databricks is not configured.
    upload_raw = BashOperator(
        task_id="upload_raw",
        bash_command=f"{PYTHON} src/upload_raw.py --year {YEAR} --month {MONTH}",
        skip_on_exit_code=99,
        **PATIENT,
    )
    # The silver tables in the cloud. Skipped together with the upload.
    build_silver = BashOperator(
        task_id="build_silver",
        bash_command=f"{PYTHON} src/build_silver.py --year {YEAR} --month {MONTH}",
        pool="cloud",
        **PATIENT,
    )
    check_data_cloud = BashOperator(
        task_id="check_data_cloud",
        bash_command=f"{DBT_BUILD} --target databricks --select path:seeds path:models/staging",
        pool="cloud",
        retries=0,
    )
    dbt_build_cloud = BashOperator(
        task_id="dbt_build_cloud",
        bash_command=f"{DBT_BUILD} --target databricks --select path:models/marts",
        pool="cloud",
        retries=1,
    )
    # The pools warehouse (Postgres) and cloud (Databricks) have one slot each, so two tasks
    # that write to the same system never run at the same time.
    load = BashOperator(
        task_id="load",
        bash_command=f"{PYTHON} src/load.py --year {YEAR} --month {MONTH}",
        pool="warehouse",
    )
    # The gate: bad data stops here. No retries, because waiting does not repair data.
    check_data = BashOperator(
        task_id="check_data",
        bash_command=f"{DBT_BUILD} --select path:seeds path:models/staging",
        pool="warehouse",
        retries=0,
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT_BUILD} --select path:models/marts",
        pool="warehouse",
        retries=1,
    )

    downloads = [download_trips, extract_weather]
    downloads >> upload_raw >> build_silver >> check_data_cloud >> dbt_build_cloud
    downloads >> load >> check_data >> dbt_build
