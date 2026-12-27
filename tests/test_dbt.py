"""Runs the whole path on tiny data: files -> load.py -> dbt build -> star schema."""

import pytest
from dbt.cli.main import dbtRunner

import load
from conftest import REPO
from fake_files import full_month, write_trips, write_weather

# The same two steps as in the Airflow DAG. One plain dbt build is not enough: dbt holds a
# table back only if that table reads everything the failed check reads.
GATE = ["--select", "path:seeds", "path:models/staging"]


@pytest.fixture
def build(project, monkeypatch, tmp_path_factory):
    """A function that runs dbt build, checks included, and returns the names of what failed."""
    monkeypatch.setenv("DBT_TARGET_PATH", str(tmp_path_factory.mktemp("target")))
    monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path_factory.mktemp("logs")))
    folder = str(REPO / "dbt")

    def run(*options):
        command = ["--quiet", "build", "--project-dir", folder, "--profiles-dir", folder, *options]
        result = dbtRunner().invoke(command)
        assert result.exception is None
        return [r.node.name for r in result.result if r.status in ("fail", "error")]

    return run


def test_models_can_be_read_for_databricks(monkeypatch, tmp_path):
    """No connection needed: finds broken macros and references before the cloud does."""
    monkeypatch.setenv("DBT_TARGET_PATH", str(tmp_path / "target"))
    monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path / "logs"))
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.setenv(name, "unused")
    monkeypatch.setenv("DATABRICKS_HOST", "https://example.cloud.databricks.com")
    monkeypatch.setenv("DATABRICKS_HTTP_PATH", "/sql/1.0/warehouses/unused")
    monkeypatch.setenv("DATABRICKS_TOKEN", "unused")
    folder = str(REPO / "dbt")
    where = ["--target", "databricks", "--project-dir", folder, "--profiles-dir", folder]
    result = dbtRunner().invoke(["--quiet", "parse", *where])
    assert result.success, result.exception
    sources = {source.relation_name for source in result.result.sources.values()}
    assert "`taxi_weather`.`silver`.`trips`" in sources


def test_no_view_reads_another_view(project, db, build, monkeypatch):
    """On Postgres, dbt can deadlock when it rebuilds two views below the same view."""
    write_trips(project, full_month())
    load_month(monkeypatch, 11)
    assert build() == []
    query = """
        SELECT DISTINCT top.relname, below.relname
        FROM pg_depend d
        JOIN pg_rewrite r ON r.oid = d.objid
        JOIN pg_class top ON top.oid = r.ev_class
        JOIN pg_class below ON below.oid = d.refobjid AND below.oid <> top.oid
        WHERE below.relkind = 'v' AND top.relnamespace = 'analytics_staging'::regnamespace
    """
    assert db.execute(query).fetchall() == []


def load_month(monkeypatch, month):
    monkeypatch.setattr("sys.argv", ["load.py", "--year", "2026", "--month", str(month)])
    load.main()


def fact_by_month(db):
    query = "SELECT source_month::text, count(*), min(built_at) FROM analytics.fact_trips GROUP BY 1"
    return {month: (trips, built_at) for month, trips, built_at in db.execute(query)}


def test_star_schema_follows_the_loads(project, db, build, monkeypatch):
    write_trips(project, [*full_month(), {"fare_amount": 30.0}])
    load_month(monkeypatch, 11)
    assert build() == []
    first = fact_by_month(db)
    assert first["2026-11-01"][0] == 31

    # Nothing new was loaded, so nothing is rebuilt.
    assert build() == []
    assert fact_by_month(db) == first

    # A new month is added, and the old one is left alone.
    write_trips(project, full_month(month=10), month=10)
    write_weather(project, month=10)
    load_month(monkeypatch, 10)
    assert build() == []
    second = fact_by_month(db)
    assert second["2026-10-01"][0] == 31
    assert second["2026-11-01"] == first["2026-11-01"]

    # TLC corrects November and one trip is gone: it must also go from the star schema.
    write_trips(project, full_month())
    load_month(monkeypatch, 11)
    assert build() == []
    third = fact_by_month(db)
    assert third["2026-11-01"][0] == 30
    assert third["2026-10-01"] == second["2026-10-01"]

    # The mart has every zone and hour, with 0 where nobody took a taxi.
    mart = """
        SELECT count(*), sum(trips), count(*) FILTER (WHERE trips = 0)
        FROM analytics.mart_hourly_demand_weather
    """
    hours = 744 + 721
    assert db.execute(mart).fetchone() == (2 * hours, 61, 2 * hours - 61)


def test_one_broken_record_stops_at_the_gate(project, db, build, monkeypatch):
    write_trips(project, full_month())
    load_month(monkeypatch, 11)
    assert build() == []
    good = fact_by_month(db)

    write_trips(project, [*full_month(), {"PULocationID": 999}])  # this zone does not exist
    load_month(monkeypatch, 11)
    assert build(*GATE) == ["pickup_zone_exists"]
    assert fact_by_month(db) == good  # the star schema still has the last good data


REFUND = {"fare_amount": -14.2}
OTHER = {"fare_amount": 20.0}  # another ride, not a copy of a good one
BROKEN = {
    "dropoff_zone_exists": [OTHER | {"DOLocationID": 999}],
    "payment_type_exists": [OTHER | {"payment_type": 9}],
    "tip_is_possible": [OTHER | {"tip_amount": -3.0}],
    "fare_is_possible": [{"fare_amount": 50000.0}],
    "passenger_count_missing_only_for_flex_fare": [OTHER | {"passenger_count": None}],
    "few_impossible_speeds_or_durations": [OTHER | {"trip_distance": 90.0}],  # 90 miles in 20 minutes
    "not_too_many_rejected_trips": [REFUND] * 10,
}


def test_each_check_catches_its_own_problem(project, db, build, monkeypatch):
    for check, extra_trips in BROKEN.items():
        write_trips(project, [*full_month(), *extra_trips])
        load_month(monkeypatch, 11)
        assert build(*GATE) == [check]

    write_trips(project, full_month()[1:])  # nothing on 1 November
    load_month(monkeypatch, 11)
    assert build(*GATE) == ["every_day_has_trips"]

    write_trips(project, full_month())
    load_month(monkeypatch, 11)
    db.execute("DELETE FROM clean.weather_hourly WHERE hour_utc = '2026-11-10 14:00+00'")
    assert build(*GATE) == ["every_weather_hour_arrived"]

    load_month(monkeypatch, 11)
    db.execute("UPDATE clean.weather_hourly SET temperature_c = 99 WHERE hour_utc = '2026-11-10 14:00+00'")
    assert build(*GATE) == ["temperature_is_possible"]

    load_month(monkeypatch, 11)
    db.execute("UPDATE clean.trips SET fare_amount = NULL WHERE pickup_at::date = '2026-11-10'")
    assert build(*GATE) == ["fare_missing_only_for_flex_fare"]
