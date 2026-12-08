import argparse
import logging
import random
import time
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

log = logging.getLogger("profile_trips")


def setup_logging():
    logging.Formatter.converter = time.gmtime  # timestamps in UTC
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )


def parse_args():
    parser = argparse.ArgumentParser(description="Profile one month of trips.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def profile(parquet):
    log.info("rows=%d columns=%d", parquet.metadata.num_rows,
             parquet.metadata.num_columns)
    for name in parquet.schema_arrow.names:
        column = parquet.read(columns=[name])[name]
        result = pc.min_max(column)
        log.info("%s type=%s nulls=%d min=%s max=%s", name, column.type,
                 column.null_count, result["min"].as_py(), result["max"].as_py())


def save_sample(parquet, out):
    random.seed(42)
    table = parquet.read()
    indices = random.sample(range(table.num_rows), 10_000)
    out.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table.take(indices), out)
    log.info("sample saved: %s", out)


def main():
    setup_logging()
    args = parse_args()
    month = f"{args.month:02d}"  # 9 -> 09
    folder = Path(f"data/raw/yellow/year={args.year}/month={month}")
    path = folder / f"yellow_tripdata_{args.year}-{month}.parquet"

    if not path.exists():
        log.error("file not found: %s (run scripts/download.sh first)", path)
        raise SystemExit(1)

    parquet = pq.ParquetFile(path)
    profile(parquet)
    save_sample(parquet, Path(f"data/sample/yellow_{args.year}-{month}_sample.parquet"))


if __name__ == "__main__":
    main()