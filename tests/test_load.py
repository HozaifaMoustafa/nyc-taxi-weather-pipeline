"""Tests for src/load.py and the SQL it runs, on a tiny month in a real Postgres.

November 2026 is used on purpose: the clocks go back, so 1 am happens twice.
"""

from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fake_files import write_trips, write_weather

import load


def run(monkeypatch, month=11):
    monkeypatch.setattr("sys.argv", ["load.py", "--year", "2026", "--month", str(month)])
    load.main()


def rows(db, query):
    return db.execute(query).fetchall()


BAD_TRIPS = {
    "before the month": {"tpep_pickup_datetime": datetime(2026, 10, 31, 23, 59)},
    "after the month": {
        "tpep_pickup_datetime": datetime(2026, 12, 1),
        "tpep_dropoff_datetime": datetime(2026, 12, 1, 0, 9),
    },
    "ends before it starts": {"tpep_dropoff_datetime": datetime(2026, 11, 10, 9, 0)},
    "zero distance": {"trip_distance": 0.0},
    "impossible distance": {"trip_distance": 232644.8},
    "refund": {"fare_amount": -14.2},
}


@pytest.mark.parametrize("bad", BAD_TRIPS.values(), ids=BAD_TRIPS.keys())
def test_bad_trip_stays_in_raw_but_not_in_clean(project, db, monkeypatch, bad):
    write_trips(project, [{}, bad])
    run(monkeypatch)
    assert rows(db, "SELECT count(*) FROM raw.trips") == [(2,)]
    assert rows(db, "SELECT count(*) FROM clean.trips") == [(1,)]


def test_flex_fare_trip_without_passenger_count_is_kept(project, db, monkeypatch):
    write_trips(project, [{"payment_type": 0, "passenger_count": None}])
    run(monkeypatch)
    assert rows(db, "SELECT payment_type, passenger_count FROM clean.trips") == [(0, None)]


def test_ride_recorded_twice_is_counted_once(project, db, monkeypatch):
    """The source has some rides as flex fare and again as a meter trip. Keep the flex fare row."""
    flex = {"payment_type": 0, "passenger_count": None, "tip_amount": 5.0}
    write_trips(project, [flex, {"tip_amount": 0.0}])
    run(monkeypatch)
    assert rows(db, "SELECT payment_type, tip_amount FROM clean.trips") == [(0, 5)]


def test_similar_ride_with_another_fare_is_kept(project, db, monkeypatch):
    write_trips(project, [{"payment_type": 0, "passenger_count": None}, {"fare_amount": 15.0}])
    run(monkeypatch)
    assert rows(db, "SELECT count(*) FROM clean.trips") == [(2,)]


def test_loading_twice_changes_nothing(project, db, monkeypatch):
    write_trips(project, [{}, {}, {"fare_amount": 30.0}])  # two equal trips: both must stay
    everything = "SELECT * FROM clean.trips ORDER BY fare_amount"
    weather = "SELECT * FROM clean.weather_hourly ORDER BY hour_utc"
    run(monkeypatch)
    first = rows(db, everything), rows(db, weather)
    run(monkeypatch)
    assert (rows(db, everything), rows(db, weather)) == first
    assert len(first[0]) == 3
    assert len(first[1]) == 721  # November has one extra hour


def test_reloading_a_month_leaves_the_others_alone(project, db, monkeypatch):
    october = {
        "tpep_pickup_datetime": datetime(2026, 10, 5, 8),
        "tpep_dropoff_datetime": datetime(2026, 10, 5, 8, 20),
    }
    write_trips(project, [october], month=10)
    write_weather(project, month=10)
    write_trips(project, [{}])
    run(monkeypatch, month=10)
    run(monkeypatch)
    write_trips(project, [{}, {}])  # TLC publishes a corrected November
    run(monkeypatch)
    by_month = "SELECT to_char(source_month, 'MM'), count(*) FROM clean.trips GROUP BY 1 ORDER BY 1"
    assert rows(db, by_month) == [("10", 1), ("11", 2)]


@pytest.mark.parametrize(
    ("pickup", "hour_utc"),
    [
        (datetime(2026, 11, 1, 0, 30), datetime(2026, 11, 1, 4, tzinfo=UTC)),  # summer clock, UTC-4
        (datetime(2026, 11, 1, 1, 30), datetime(2026, 11, 1, 6, tzinfo=UTC)),  # happens twice: 2nd one
        (datetime(2026, 11, 10, 9, 15), datetime(2026, 11, 10, 14, tzinfo=UTC)),  # winter clock, UTC-5
    ],
)
def test_trip_joins_exactly_one_weather_hour(project, db, monkeypatch, pickup, hour_utc):
    write_trips(
        project, [{"tpep_pickup_datetime": pickup, "tpep_dropoff_datetime": pickup + timedelta(minutes=9)}]
    )
    run(monkeypatch)
    joined = "SELECT hour_utc FROM clean.trips JOIN clean.weather_hourly ON hour_utc = pickup_hour_utc"
    assert rows(db, joined) == [(hour_utc,)]


def test_crash_in_the_middle_keeps_the_old_data(project, db, monkeypatch):
    write_trips(project, [{}])
    run(monkeypatch)
    write_trips(project, [{}, {}])

    def crash(*args):
        raise RuntimeError("crash")

    monkeypatch.setattr(load, "load_raw_weather", crash)  # runs after the trips were replaced
    with pytest.raises(RuntimeError, match="crash"):
        run(monkeypatch)
    assert rows(db, "SELECT count(*) FROM raw.trips") == [(1,)]


def test_new_column_in_the_file_stops_the_load(project, monkeypatch):
    write_trips(project, [{}])
    path = next(project.glob("data/raw/yellow/*/*/*.parquet"))
    table = pq.read_table(path)
    pq.write_table(table.append_column("surprise", pa.array([1])), path)
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch)
    assert stop.value.code == 1
