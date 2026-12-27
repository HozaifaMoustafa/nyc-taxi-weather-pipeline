"""Small fake source files for the database tests."""

import json
from datetime import datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq

from extract_weather import VARIABLES, month_range_utc

GOOD_TRIP = {
    "VendorID": 1,
    "tpep_pickup_datetime": datetime(2026, 11, 10, 9, 15),
    "tpep_dropoff_datetime": datetime(2026, 11, 10, 9, 35),
    "passenger_count": 1,
    "trip_distance": 2.5,
    "RatecodeID": 1,
    "store_and_fwd_flag": "N",
    "PULocationID": 1,
    "DOLocationID": 2,
    "payment_type": 1,
    "fare_amount": 14.2,
    "extra": 0.0,
    "mta_tax": 0.5,
    "tip_amount": 3.0,
    "tolls_amount": 0.0,
    "improvement_surcharge": 1.0,
    "total_amount": 18.7,
    "congestion_surcharge": 2.5,
    "Airport_fee": 0.0,
    "cbd_congestion_fee": 0.75,
    "request_source": None,
}
SCHEMA = pa.schema(
    [
        (name, pa.timestamp("us") if isinstance(value, datetime) else pa.scalar(value).type)
        for name, value in GOOD_TRIP.items()
        if value is not None
    ]
    + [("request_source", pa.string())]
)


def write_trips(folder, trips, year=2026, month=11):
    path = folder / f"data/raw/yellow/year={year}/month={month:02d}"
    path = path / f"yellow_tripdata_{year}-{month:02d}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([GOOD_TRIP | trip for trip in trips], schema=SCHEMA), path)


def write_weather(folder, year=2026, month=11):
    """Whole UTC days, like the real API. The temperature changes every hour."""
    start, end = (t.replace(hour=0) for t in month_range_utc(year, month))
    hours = [start + timedelta(hours=h) for h in range(int((end - start).total_seconds() // 3600) + 24)]
    hourly = {"time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours]}
    hourly |= {name: [0] * len(hours) for name in VARIABLES}
    hourly["temperature_2m"] = [i % 300 / 10 for i in range(len(hours))]  # 0.0 to 29.9
    path = folder / f"data/raw/weather/year={year}/month={month:02d}/weather_{year}-{month:02d}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"hourly": hourly}))


def full_month(year=2026, month=11):
    """One good trip for every day: the smallest month that passes all checks."""
    first = datetime(year, month, 1, 9, 15)
    days = ((first + timedelta(days=31)).replace(day=1) - first.replace(day=1)).days
    pickups = [first + timedelta(days=day) for day in range(days)]
    return [
        {"tpep_pickup_datetime": pickup, "tpep_dropoff_datetime": pickup + timedelta(minutes=20)}
        for pickup in pickups
    ]
