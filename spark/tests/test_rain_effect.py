"""Tests for spark/rain_effect.py on a small invented year, with Spark on this computer."""

import os
import sys
from datetime import datetime, timedelta

import pytest
from pyspark.sql import SparkSession

import rain_effect as job


@pytest.fixture(scope="module")
def spark():
    os.environ["PYSPARK_PYTHON"] = sys.executable  # the workers must use the same Python
    session = (
        SparkSession.builder.master("local[2]")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", 4)
        .config("spark.ui.enabled", False)
        .getOrCreate()
    )
    yield session
    session.stop()


WEATHER = "hour_utc timestamp, precipitation_mm double, snowfall_cm double"
DEMAND = "pickup_hour_utc timestamp, pu_location_id int, trips long"


def make_hours(spark, rain_factor):
    """September: 100 trips in every dry hour, rain on every third day."""
    start = datetime(2026, 9, 1, 4)  # midnight in New York
    hours = [start + timedelta(hours=h) for h in range(720)]
    rainy = [((hour - start).days % 3) == 0 for hour in hours]
    weather = [(hour, 2.0 if wet else 0.0, 0.0) for hour, wet in zip(hours, rainy, strict=True)]
    trips = [int(100 * rain_factor) if wet else 100 for wet in rainy]
    demand = [(hour, 1, count) for hour, count in zip(hours, trips, strict=True)]
    return job.city_hours(spark.createDataFrame(demand, DEMAND), spark.createDataFrame(weather, WEATHER))


def test_finds_the_effect_we_put_in(spark):
    rows = {r.month: r for r in job.effects(make_hours(spark, 1.2), replicas=50).collect()}
    assert set(rows) == {"2026-09", "all"}
    assert rows["all"].change_pct == rows["all"].low_pct == rows["all"].high_pct == 20.0


def test_finds_nothing_when_there_is_nothing(spark):
    row = job.effects(make_hours(spark, 1.0), replicas=20).filter("month = 'all'").first()
    assert (row.change_pct, row.low_pct, row.high_pct) == (0.0, 0.0, 0.0)


def test_hours_use_the_new_york_clock_and_keep_the_empty_ones(spark):
    weather = [
        (datetime(2026, 9, 1, 3), 0.0, 0.0),  # still 31 August, 11 pm in New York
        (datetime(2026, 9, 1, 4), 0.3, 0.0),
        (datetime(2026, 1, 5, 5), 3.0, 1.5),
        (datetime(2026, 1, 5, 6), 0.5, 0.0),
    ]
    midnight = datetime(2026, 9, 1, 4)
    demand = spark.createDataFrame([(midnight, 1, 7), (midnight, 2, 5)], DEMAND)
    hours = job.city_hours(demand, spark.createDataFrame(weather, WEATHER)).orderBy("month", "hour").collect()
    found = [(r.month, r.hour, r.weather, r.trips) for r in hours]
    assert found == [
        ("2026-01", 0, "snow", 0),
        ("2026-01", 1, "rain", 0),
        ("2026-08", 23, "dry", 0),
        ("2026-09", 0, "drizzle", 12),
    ]


def test_random_weights_are_fair_and_repeatable(spark):
    hours = make_hours(spark, 1.0)

    def total_weights():
        totals = job.with_replicas(hours, 200).groupBy("replica").agg({"weight": "sum"}).orderBy("replica")
        return [total for _, total in totals.collect()]

    totals = total_weights()
    assert totals == total_weights()
    assert totals[0] == 720  # replica 0 is the real month
    assert sum(totals[1:]) / 200 == pytest.approx(720, rel=0.05)
