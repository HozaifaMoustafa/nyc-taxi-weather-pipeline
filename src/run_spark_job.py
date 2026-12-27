"""Send spark/rain_effect.py to Databricks, run it there and wait for the result.

Usage: python src/run_spark_job.py --first-month 2025-11-01 --last-month 2026-10-01
Needs DATABRICKS_HOST and DATABRICKS_TOKEN. The months must be in the silver tables.
"""

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError, OperationFailed
from databricks.sdk.service.compute import Environment
from databricks.sdk.service.jobs import JobEnvironment, SparkPythonTask, SubmitTask
from databricks.sdk.service.workspace import ImportFormat

from common.log import setup_logging

log = logging.getLogger("run_spark_job")

JOB_FILE = Path(__file__).resolve().parents[1] / "spark" / "rain_effect.py"
WORKSPACE_FOLDER = "/Workspace/Shared/taxi_weather"
DEMAND_PATH = "/Volumes/taxi_weather/gold/files/hourly_zone_demand"
EFFECT_TABLE = "taxi_weather.gold.weather_effect"


def first_of_month(text):
    day = date.fromisoformat(text)
    if day.day != 1:
        raise argparse.ArgumentTypeError(f"{text} is not the first day of a month")
    return day


def parse_args():
    parser = argparse.ArgumentParser(description="Run the Spark job on Databricks.")
    parser.add_argument("--first-month", type=first_of_month, required=True)
    parser.add_argument("--last-month", type=first_of_month, required=True)
    return parser.parse_args()


def main():
    setup_logging()
    args = parse_args()
    parameters = [
        f"--first-month={args.first_month}",
        f"--last-month={args.last_month}",
        f"--demand-path={DEMAND_PATH}",
        f"--effect-table={EFFECT_TABLE}",
    ]
    try:
        client = WorkspaceClient()
        remote = f"{WORKSPACE_FOLDER}/{JOB_FILE.name}"
        client.workspace.mkdirs(WORKSPACE_FOLDER)
        with JOB_FILE.open("rb") as content:
            client.workspace.upload(remote, content, format=ImportFormat.AUTO, overwrite=True)

        task = SubmitTask(
            task_key="rain_effect",
            spark_python_task=SparkPythonTask(python_file=remote, parameters=parameters),
            environment_key="default",
        )
        # No cluster: Databricks finds the computers and stops them after the job (serverless).
        serverless = JobEnvironment("default", spec=Environment(environment_version="4"))
        waiter = client.jobs.submit(run_name="taxi rain effect", tasks=[task], environments=[serverless])
        log.info("started run %s", waiter.run_id)
        run = waiter.result(timeout=timedelta(minutes=30))
        output = client.jobs.get_run_output(run.tasks[0].run_id)
    except (DatabricksError, OperationFailed, TimeoutError) as error:
        log.error("spark job failed: %s", error)
        raise SystemExit(1) from error
    log.info("finished in %d s", (run.end_time - run.start_time) / 1000)
    print(output.logs or "")


if __name__ == "__main__":
    main()
