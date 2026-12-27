"""Load one month of trips and weather into Postgres: files -> raw -> clean.

Usage: python src/load.py --year 2026 --month 9
Needs POSTGRES_USER, POSTGRES_PASSWORD and POSTGRES_DB in the environment.

Safe to rerun (idempotent): loading a month again replaces that month and leaves
the others alone. Trips have no id, so their month is emptied and refilled.
Weather has a natural key (the hour), so it is upserted with ON CONFLICT.
"""

import argparse
import io
import logging
import os
from datetime import date
from pathlib import Path

import psycopg
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from common.log import setup_logging

log = logging.getLogger("load")

ZONES_CSV = Path("data/raw/zones/taxi_zone_lookup.csv")

# Parquet column -> raw.trips column.
TRIP_COLUMNS = {
    "VendorID": "vendor_id",
    "tpep_pickup_datetime": "pickup_at",
    "tpep_dropoff_datetime": "dropoff_at",
    "passenger_count": "passenger_count",
    "trip_distance": "trip_distance",
    "RatecodeID": "ratecode_id",
    "store_and_fwd_flag": "store_and_fwd_flag",
    "PULocationID": "pu_location_id",
    "DOLocationID": "do_location_id",
    "payment_type": "payment_type",
    "fare_amount": "fare_amount",
    "extra": "extra",
    "mta_tax": "mta_tax",
    "tip_amount": "tip_amount",
    "tolls_amount": "tolls_amount",
    "improvement_surcharge": "improvement_surcharge",
    "total_amount": "total_amount",
    "congestion_surcharge": "congestion_surcharge",
    "Airport_fee": "airport_fee",
    "cbd_congestion_fee": "cbd_congestion_fee",
    "request_source": "request_source",
}
OPTIONAL = {"request_source"}  # TLC added it in June 2026


def parse_args():
    parser = argparse.ArgumentParser(description="Load one month of trips and weather into Postgres.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def connect():
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
    )


def empty_partition(cur, table, month):
    """Create the month's partition if needed, then empty it."""
    partition = f"{table}_{month:%Y_%m}"
    cur.execute(f"CREATE TABLE IF NOT EXISTS {partition} PARTITION OF {table} FOR VALUES IN ('{month}')")
    cur.execute(f"TRUNCATE {partition}")


def load_zones(cur):
    """Upsert: new zones are added, existing ones updated."""
    cur.execute("CREATE TEMP TABLE new_zones (LIKE raw.zones) ON COMMIT DROP")
    with cur.copy("COPY new_zones FROM STDIN WITH (FORMAT csv, HEADER)") as copy:
        copy.write(ZONES_CSV.read_bytes())
    cur.execute("""
        INSERT INTO raw.zones SELECT * FROM new_zones
        ON CONFLICT (location_id) DO UPDATE
        SET borough = EXCLUDED.borough, zone = EXCLUDED.zone, service_zone = EXCLUDED.service_zone
    """)


def load_raw_trips(cur, parquet, month):
    """Stream the Parquet file into COPY in batches, so memory stays small."""
    empty_partition(cur, "raw.trips", month)
    source_columns = [name for name in TRIP_COLUMNS if name in parquet.schema_arrow.names]
    columns = ", ".join(TRIP_COLUMNS[name] for name in source_columns)
    no_header = pacsv.WriteOptions(include_header=False)
    partition = f"raw.trips_{month:%Y_%m}"
    cur.execute(f"ALTER TABLE {partition} ALTER source_month SET DEFAULT '{month}'")
    with cur.copy(f"COPY {partition} ({columns}) FROM STDIN WITH (FORMAT csv)") as copy:
        for batch in parquet.iter_batches(columns=source_columns):
            buffer = io.BytesIO()
            pacsv.write_csv(batch, buffer, no_header)
            copy.write(buffer.getvalue())


def load_raw_weather(cur, path, month):
    cur.execute(
        """
        INSERT INTO raw.weather (source_month, response) VALUES (%s, %s)
        ON CONFLICT (source_month) DO UPDATE SET response = EXCLUDED.response, loaded_at = now()
        """,
        (month, path.read_text()),
    )


def count(cur, table, month):
    return cur.execute(f"SELECT count(*) FROM {table} WHERE source_month = %s", (month,)).fetchone()[0]


def main():
    setup_logging()
    args = parse_args()
    month = date(args.year, args.month, 1)
    folder = f"year={month:%Y}/month={month:%m}"
    trips_path = Path(f"data/raw/yellow/{folder}/yellow_tripdata_{month:%Y-%m}.parquet")
    weather_path = Path(f"data/raw/weather/{folder}/weather_{month:%Y-%m}.json")

    for file, script in (
        (ZONES_CSV, "scripts/download.sh"),
        (trips_path, "scripts/download.sh"),
        (weather_path, "src/extract_weather.py"),
    ):
        if not file.exists():
            log.error("file not found: %s (run %s first)", file, script)
            raise SystemExit(1)

    parquet = pq.ParquetFile(trips_path)
    # Stop if TLC added, removed or renamed a column.
    changed = (set(parquet.schema_arrow.names) ^ set(TRIP_COLUMNS)) - OPTIONAL
    if changed:
        log.error("columns differ from raw.trips: %s", sorted(changed))
        raise SystemExit(1)

    # One transaction: if anything fails, the old data is still there.
    with connect() as conn, conn.cursor() as cur:
        cur.execute(Path("sql/schema.sql").read_text())
        load_zones(cur)
        load_raw_trips(cur, parquet, month)
        load_raw_weather(cur, weather_path, month)

        raw = count(cur, "raw.trips", month)
        if raw != parquet.metadata.num_rows:
            raise RuntimeError(f"loaded {raw} trips, file has {parquet.metadata.num_rows}")

        # Fresh statistics before every step that reads the new rows. Without them Postgres
        # guesses, and cleaning one month took minutes instead of seconds.
        cur.execute(f"ANALYZE raw.trips_{month:%Y_%m}")
        cur.execute("SET LOCAL work_mem = '256MB'")  # room to compare rides in memory

        empty_partition(cur, "clean.trips", month)
        cur.execute(Path("sql/clean_trips.sql").read_text(), {"month": month})
        cur.execute(Path("sql/clean_weather.sql").read_text(), {"month": month})
        hours = cur.rowcount
        clean = count(cur, "clean.trips", month)
        cur.execute(f"ANALYZE clean.trips_{month:%Y_%m}")
        cur.execute("ANALYZE clean.weather_hourly")

    log.info("loaded %s: raw trips=%d clean trips=%d weather hours=%d", f"{month:%Y-%m}", raw, clean, hours)


if __name__ == "__main__":
    main()
