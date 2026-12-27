"""Checks the DAG without running it. Needs Airflow, so it has its own job in CI."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from airflow.dag_processing.dagbag import DagBag

DAGS = Path(__file__).resolve().parents[1] / "dags"


@pytest.fixture(scope="module")
def dag():
    bag = DagBag(dag_folder=str(DAGS))
    assert bag.import_errors == {}
    return bag.dags["taxi_weather_monthly"]


def test_order_of_the_tasks(dag):
    before = {task.task_id: task.upstream_task_ids for task in dag.tasks}
    assert before == {
        "download_trips": set(),
        "extract_weather": set(),
        "upload_raw": {"download_trips", "extract_weather"},
        "build_silver": {"upload_raw"},
        "check_data_cloud": {"build_silver"},
        "dbt_build_cloud": {"check_data_cloud"},
        "load": {"download_trips", "extract_weather"},
        "check_data": {"load"},
        "dbt_build": {"check_data"},
    }


def test_steps_on_other_servers_can_wait_longer_than_a_day(dag):
    """The weather API and Databricks Free Edition both have a daily limit."""
    for name in ("download_trips", "extract_weather", "upload_raw", "build_silver"):
        task = dag.get_task(name)
        assert task.retry_exponential_backoff
        assert sum((task.retry_delay * 2**n for n in range(task.retries)), timedelta()) > timedelta(days=1)


def test_bad_data_is_not_retried(dag):
    """Waiting does not repair data, so the alert goes out at once."""
    assert dag.get_task("check_data").retries == dag.get_task("check_data_cloud").retries == 0


def test_every_task_has_a_time_limit_and_an_alert(dag):
    assert all(task.execution_timeout and task.on_failure_callback for task in dag.tasks)


def test_warehouse_tasks_share_the_one_slot_pool(dag):
    """fact_trips can miss a month if dbt runs while that month is loading."""
    for name in ("load", "check_data", "dbt_build"):
        assert dag.get_task(name).pool == "warehouse"
    for name in ("build_silver", "check_data_cloud", "dbt_build_cloud"):
        assert dag.get_task(name).pool == "cloud"


@pytest.mark.parametrize(
    ("run_date", "month"),
    [("2026-12-15", "2026-09"), ("2026-10-15", "2026-07"), ("2027-01-15", "2026-10")],
)
def test_a_run_handles_the_month_three_months_earlier(dag, run_date, month):
    run = SimpleNamespace(logical_date=datetime.fromisoformat(run_date).replace(hour=11, tzinfo=UTC))
    assert dag.user_defined_macros["data_month"](run, {"month": None}) == month


def test_a_chosen_month_wins(dag):
    run = SimpleNamespace(logical_date=None, run_after=datetime(2026, 12, 26, tzinfo=UTC))
    assert dag.user_defined_macros["data_month"](run, {"month": "2026-08"}) == "2026-08"
    assert dag.user_defined_macros["data_month"](run, {"month": None}) == "2026-09"


@pytest.mark.parametrize("month", ["2026-13", "2026-9", "2026-09; rm -rf data"])
def test_a_wrong_month_is_refused(dag, month):
    with pytest.raises(ValueError):
        dag.params.get_param("month").resolve(month)
