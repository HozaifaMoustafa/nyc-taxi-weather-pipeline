"""Load the zone CSV and one month of trips into Postgres (schema raw).

Usage: python src/load_raw.py --year 2026 --month 9
Needs POSTGRES_USER, POSTGRES_PASSWORD and POSTGRES_DB in the environment.

This replaces whatever is in the tables, so they hold one month at a time.
Loading several months side by side is Week 7.
"""

import argparse
import io
import logging
import os
import time
from pathlib import Path

import psycopg
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

log = logging.getLogger("load_raw")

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


def setup_logging():
    logging.Formatter.converter = time.gmtime  # timestamps in UTC
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )


def parse_args():
    parser = argparse.ArgumentParser(description="Load one month of trips into Postgres.")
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


def load_zones(cur):
    with cur.copy("COPY raw.zones FROM STDIN WITH (FORMAT csv, HEADER)") as copy:
        copy.write(ZONES_CSV.read_bytes())


def load_trips(cur, parquet):
    """Stream the Parquet file into COPY in batches, so memory stays small."""
    columns = ", ".join(TRIP_COLUMNS.values())
    no_header = pacsv.WriteOptions(include_header=False)
    with cur.copy(f"COPY raw.trips ({columns}) FROM STDIN WITH (FORMAT csv)") as copy:
        for batch in parquet.iter_batches(columns=list(TRIP_COLUMNS)):
            buffer = io.BytesIO()
            pacsv.write_csv(batch, buffer, no_header)
            copy.write(buffer.getvalue())


def count(cur, table):
    return cur.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def main():
    setup_logging()
    args = parse_args()
    month = f"{args.month:02d}"  # 9 -> 09
    folder = Path(f"data/raw/yellow/year={args.year}/month={month}")
    path = folder / f"yellow_tripdata_{args.year}-{month}.parquet"

    for file in (ZONES_CSV, path):
        if not file.exists():
            log.error("file not found: %s (run scripts/download.sh first)", file)
            raise SystemExit(1)

    parquet = pq.ParquetFile(path)
    # Stop if TLC added, removed or renamed a column.
    changed = set(parquet.schema_arrow.names) ^ set(TRIP_COLUMNS)
    if changed:
        log.error("columns differ from raw.trips: %s", sorted(changed))
        raise SystemExit(1)

    # One transaction: if anything fails, the old data is still there.
    with connect() as conn, conn.cursor() as cur:
        cur.execute(Path("sql/schema.sql").read_text())
        cur.execute("TRUNCATE raw.zones, raw.trips")
        load_zones(cur)
        load_trips(cur, parquet)

        zones, trips = count(cur, "raw.zones"), count(cur, "raw.trips")
        if trips != parquet.metadata.num_rows:
            raise RuntimeError(f"loaded {trips} trips, file has {parquet.metadata.num_rows}")
        cur.execute("ANALYZE raw.trips")  # fresh statistics for the query planner

    log.info("loaded zones=%d trips=%d", zones, trips)


if __name__ == "__main__":
    main()
