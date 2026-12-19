"""Tests for src/profile_trips.py on a tiny hand-made Parquet file.

Each bad row is planted on purpose, so we know the exact counts the
data-quality checks must return.
"""

from datetime import datetime

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import profile_trips as pt


@pytest.fixture
def trips_file(tmp_path):
    t = pa.table(
        {
            "tpep_pickup_datetime": pa.array(
                [
                    datetime(2026, 9, 1, 0, 5),
                    datetime(2026, 9, 15, 12, 0),
                    datetime(2026, 8, 31, 23, 59),  # before the month
                    datetime(2026, 10, 1, 0, 0),  # after the month (end is exclusive)
                    datetime(2026, 9, 30, 23, 59),
                ],
                type=pa.timestamp("us"),
            ),
            "tpep_dropoff_datetime": pa.array(
                [
                    datetime(2026, 9, 1, 0, 20),
                    datetime(2026, 9, 15, 11, 0),  # dropoff before pickup
                    datetime(2026, 9, 1, 0, 10),
                    datetime(2026, 10, 1, 0, 15),
                    datetime(2026, 10, 1, 0, 5),
                ],
                type=pa.timestamp("us"),
            ),
            "passenger_count": pa.array([1, 0, None, 2, 1], type=pa.int64()),
            "trip_distance": [2.5, 0.0, 1.1, 0.0, 150.0],
            "fare_amount": [12.0, -5.0, 8.0, 10.0, 300.0],
            "tip_amount": [2.0, 0.0, -1.0, 1.0, 0.0],
            "total_amount": [15.0, -5.0, 9.0, 12.0, 310.0],
            "store_and_fwd_flag": ["N", "N", None, "Y", "N"],
        }
    )
    path = tmp_path / "trips.parquet"
    pq.write_table(t, path, row_group_size=2)  # 3 row groups, to test the sampler
    return path


def test_row_count_from_metadata(trips_file):
    assert pt.row_count_from_metadata(trips_file) == 5


def test_profile_columns(trips_file):
    cols = {c["column"]: c for c in pt.profile_columns(trips_file)}
    assert cols["passenger_count"]["nulls"] == 1
    assert cols["passenger_count"]["null_pct"] == 20.0
    assert cols["fare_amount"]["min"] == -5.0
    assert cols["fare_amount"]["max"] == 300.0
    assert cols["tpep_pickup_datetime"]["min"] == "2026-08-31T23:59:00"
    assert cols["store_and_fwd_flag"]["max"] == "Y"


def test_quality_checks(trips_file):
    dq = pt.quality_checks(trips_file, 2026, 9)
    assert dq == {
        "negative_fare_amount": 1,
        "negative_total_amount": 1,
        "negative_tip_amount": 1,
        "zero_trip_distance": 2,
        "trip_distance_over_100mi": 1,
        "zero_passenger_count": 1,
        "null_passenger_count": 1,
        "pickup_before_month": 1,
        "pickup_after_month": 1,
        "dropoff_before_pickup": 1,
    }


@pytest.mark.parametrize(
    ("year", "month", "start", "end"),
    [
        (2026, 9, datetime(2026, 9, 1), datetime(2026, 10, 1)),
        (2026, 12, datetime(2026, 12, 1), datetime(2027, 1, 1)),  # year rollover
    ],
)
def test_month_bounds(year, month, start, end):
    assert pt.month_bounds(year, month) == (start, end)


def test_sample_is_reproducible(trips_file):
    a = pt.take_sample(trips_file, size=3, seed=42)
    b = pt.take_sample(trips_file, size=3, seed=42)
    assert a.num_rows == 3
    assert a.equals(b)


def test_sample_matches_full_table_take(trips_file):
    """Row-group-by-row-group sampling must return the same rows as a plain take."""
    idx = pt.sample_indices(5, 3, seed=7)
    expected = pq.read_table(trips_file).take(idx)
    assert pt.take_sample(trips_file, size=3, seed=7).equals(expected)


def test_sample_larger_than_file_returns_all_rows(trips_file):
    assert pt.take_sample(trips_file, size=10_000, seed=1).num_rows == 5


def test_main_missing_file_exits_1(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert pt.main(["--year", "2026", "--month", "9"]) == 1


def test_main_writes_outputs(tmp_path, monkeypatch, trips_file):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    dest = pt.trips_path(tmp_path, 2026, 9)
    dest.parent.mkdir(parents=True)
    trips_file.rename(dest)

    assert pt.main(["--year", "2026", "--month", "9", "--sample-size", "3"]) == 0
    part = tmp_path / "profiles" / "yellow" / "year=2026" / "month=09"
    assert (part / "profile.json").is_file()
    sample = pq.read_table(tmp_path / "samples" / "yellow" / "year=2026" / "month=09" / "sample.parquet")
    assert sample.num_rows == 3
    # no temp files left behind by the atomic writes
    assert not list(tmp_path.rglob("*.tmp"))
