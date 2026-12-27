"""Compare CSV and Parquet for one month of trips: size on disk and time to read.

Usage: python src/compare_formats.py --year 2026 --month 9
Writes only temporary files, removed at the end.
"""

import argparse
import tempfile
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

COLUMN = "fare_amount"


def parse_args():
    parser = argparse.ArgumentParser(description="Compare CSV and Parquet for one month.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def write_csv(table, path):
    pacsv.write_csv(table, path)


def write_csv_gz(table, path):
    with pa.CompressedOutputStream(str(path), "gzip") as out:
        pacsv.write_csv(table, out)


def read_csv(path, columns):
    return pacsv.read_csv(path, convert_options=pacsv.ConvertOptions(include_columns=columns or []))


def read_parquet(path, columns):
    return pq.read_table(path, columns=columns)


FORMATS = {
    "CSV": ("trips.csv", write_csv, read_csv),
    "CSV, gzip": ("trips.csv.gz", write_csv_gz, read_csv),
    "Parquet, snappy": ("snappy.parquet", pq.write_table, read_parquet),
    "Parquet, zstd": ("zstd.parquet", lambda t, p: pq.write_table(t, p, compression="zstd"), read_parquet),
}


def best_of_three(action):
    """The fastest of three tries: the others were slowed down by something else."""
    times = []
    for _ in range(3):
        start = time.perf_counter()
        result = action()
        times.append(time.perf_counter() - start)
    return min(times), result


def main():
    args = parse_args()
    month = f"{args.year}-{args.month:02d}"
    source = Path(f"data/raw/yellow/year={args.year}/month={args.month:02d}/yellow_tripdata_{month}.parquet")
    table = pq.read_table(source)
    print(f"{table.num_rows:,} trips, {table.num_columns} columns\n")
    print(f"| {'Format':<16} | {'Size':>7} | One column | Everything |")
    print("|---|---:|---:|---:|")
    with tempfile.TemporaryDirectory() as folder:
        for name, (file, write, read) in FORMATS.items():
            path = Path(folder) / file
            write(table, path)
            one, column = best_of_three(lambda read=read, path=path: read(path, [COLUMN]))
            everything, _ = best_of_three(lambda read=read, path=path: read(path, None))
            # The answer must be the same in every format.
            assert round(pc.sum(column[COLUMN]).as_py()) == round(pc.sum(table[COLUMN]).as_py())
            size = path.stat().st_size / 1e6
            print(f"| {name:<16} | {size:>4.0f} MB | {one * 1000:>7.0f} ms | {everything * 1000:>7.0f} ms |")


if __name__ == "__main__":
    main()
