"""Runs the whole path on tiny data: files -> load.py -> dbt build -> star schema."""

from datetime import datetime

import pytest
from conftest import REPO
from dbt.cli.main import dbtRunner
from fake_files import write_trips, write_weather

import load


@pytest.fixture
def build(project, monkeypatch, tmp_path_factory):
    """A function that runs dbt build, tests included, and fails if anything fails."""
    monkeypatch.setenv("DBT_TARGET_PATH", str(tmp_path_factory.mktemp("target")))
    monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path_factory.mktemp("logs")))
    folder = str(REPO / "dbt")

    def run():
        result = dbtRunner().invoke(["--quiet", "build", "--project-dir", folder, "--profiles-dir", folder])
        assert result.success, result.exception or [r.message for r in result.result if r.message]

    return run


def load_month(monkeypatch, month):
    monkeypatch.setattr("sys.argv", ["load.py", "--year", "2026", "--month", str(month)])
    load.main()


def test_star_schema_follows_the_loads(project, db, build, monkeypatch):
    def fact():
        query = "SELECT source_month::text, count(*), min(built_at) FROM analytics.fact_trips GROUP BY 1"
        return {month: (trips, built_at) for month, trips, built_at in db.execute(query)}

    write_trips(project, [{}, {"fare_amount": 30.0}])
    load_month(monkeypatch, 11)
    build()
    first = fact()
    assert first["2026-11-01"][0] == 2

    # Nothing new was loaded, so nothing is rebuilt.
    build()
    assert fact() == first

    # A new month is added, and the old one is left alone.
    write_weather(project, month=10)
    october = {
        "tpep_pickup_datetime": datetime(2026, 10, 5, 8),
        "tpep_dropoff_datetime": datetime(2026, 10, 5, 8, 20),
    }
    write_trips(project, [october], month=10)
    load_month(monkeypatch, 10)
    build()
    second = fact()
    assert second["2026-10-01"][0] == 1
    assert second["2026-11-01"] == first["2026-11-01"]

    # TLC corrects November and one trip is gone: it must also go from the star schema.
    write_trips(project, [{}])
    load_month(monkeypatch, 11)
    build()
    third = fact()
    assert third["2026-11-01"][0] == 1
    assert third["2026-10-01"] == second["2026-10-01"]

    # The mart has every zone and hour, with 0 where nobody took a taxi.
    mart = """
        SELECT count(*), sum(trips), count(*) FILTER (WHERE trips = 0)
        FROM analytics.mart_hourly_demand_weather
    """
    hours = 744 + 721
    assert db.execute(mart).fetchone() == (2 * hours, 2, 2 * hours - 2)
