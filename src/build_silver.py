"""Build the silver tables in Databricks for one month, from the raw files there.

Usage: python src/build_silver.py --year 2026 --month 9
Needs DATABRICKS_HOST and DATABRICKS_TOKEN. Run src/upload_raw.py for the month first.
Safe to rerun: the month is replaced.
"""

import argparse
import logging
from datetime import date
from pathlib import Path

from databricks.sdk.errors import DatabricksError

from common.databricks import Warehouse, statements
from common.log import setup_logging

log = logging.getLogger("build_silver")

SILVER_SQL = Path(__file__).resolve().parents[1] / "sql" / "databricks_silver.sql"
COUNTS = """
    SELECT (SELECT count(*) FROM taxi_weather.silver.trips WHERE source_month = :month),
           (SELECT count(*) FROM taxi_weather.silver.weather_hourly WHERE source_month = :month)
"""


def parse_args():
    parser = argparse.ArgumentParser(description="Build the silver tables for one month.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def main():
    setup_logging()
    args = parse_args()
    month = date(args.year, args.month, 1)
    try:
        warehouse = Warehouse()
        for statement in statements(SILVER_SQL.read_text()):
            warehouse.run(statement, month)
        trips, hours = (int(value) for value in warehouse.run(COUNTS, month)[0])
        if not trips or not hours:
            raise RuntimeError(f"trips={trips} weather hours={hours}: was the month uploaded?")
    except (DatabricksError, RuntimeError, ValueError) as error:
        log.error("silver tables for %s failed: %s", f"{month:%Y-%m}", error)
        raise SystemExit(1) from error
    log.info("silver %s: trips=%d weather hours=%d", f"{month:%Y-%m}", trips, hours)


if __name__ == "__main__":
    main()
