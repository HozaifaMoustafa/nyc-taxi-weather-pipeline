"""Profile one month of NYC Yellow Taxi trips (Week 3).

What it produces for a month:
  * row count straight from the Parquet footer (no data loaded)
  * per column: type, nulls, min, max
  * data-quality counts: negative fares, zero distances, dates outside the month, ...
  * a reproducible random sample (same file + same seed = same rows)

Usage:
    python src/profile_trips.py                      # month from config/settings.toml
    python src/profile_trips.py --year 2026 --month 8
    python src/profile_trips.py --sample-size 5000 --seed 7

Reads:  data/raw/yellow/year=YYYY/month=MM/yellow_tripdata_YYYY-MM.parquet
Writes: data/profiles/yellow/year=YYYY/month=MM/profile.json
        data/samples/yellow/year=YYYY/month=MM/sample.parquet
Exit code: 0 on success, 1 if the input file is missing or unreadable.
"""

import argparse
import bisect
import json
import os
import random
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from common.config import data_dir, load_settings, partition
from common.log import get_logger

log = get_logger("profile")


# ---- paths ------------------------------------------------------------------
def trips_path(root: Path, year: int, month: int) -> Path:
    name = f"yellow_tripdata_{year:04d}-{month:02d}.parquet"
    return root / "raw" / "yellow" / partition(year, month) / name


# ---- 1. row count from metadata -------------------------------------------------
def row_count_from_metadata(path: Path) -> int:
    """Read only the Parquet footer: a few KB, however big the file is.

    A Parquet file ends with a footer that stores the schema and, for every row
    group, its row count and per-column statistics. Counting rows this way costs
    the same for 10 rows or 10 million.
    """
    return pq.ParquetFile(path).metadata.num_rows


# ---- 2. per-column profile ---------------------------------------------------------
def _to_jsonable(value):
    """Arrow scalars -> plain Python values that json.dump can write."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def profile_columns(path: Path) -> list[dict]:
    """Nulls, min and max for every column.

    Reads ONE column at a time (Parquet is columnar, so this is cheap) to keep
    memory at one column instead of the whole table.
    """
    pf = pq.ParquetFile(path)
    total = pf.metadata.num_rows
    results = []
    for field in pf.schema_arrow:
        col = pf.read(columns=[field.name]).column(0)
        nulls = col.null_count
        stats = {"min": None, "max": None}
        if nulls < total and not pa.types.is_boolean(field.type):
            mm = pc.min_max(col)  # skips nulls
            stats = {"min": _to_jsonable(mm["min"].as_py()), "max": _to_jsonable(mm["max"].as_py())}
        results.append(
            {
                "column": field.name,
                "type": str(field.type),
                "nulls": nulls,
                "null_pct": round(100 * nulls / total, 2) if total else 0.0,
                **stats,
            }
        )
    return results


# ---- 3. data-quality checks ----------------------------------------------------------
def month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    """[first instant of the month, first instant of the next month)."""
    start = datetime(year, month, 1)
    end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    return start, end


def quality_checks(path: Path, year: int, month: int) -> dict[str, int]:
    """Count suspicious rows. Each count becomes a dbt test in Week 12.

    Only columns that exist are checked, so an older or newer TLC schema does
    not crash the profile.
    """
    wanted = [
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "passenger_count",
        "trip_distance",
        "fare_amount",
        "tip_amount",
        "total_amount",
    ]
    present = set(pq.ParquetFile(path).schema_arrow.names)
    t = pq.read_table(path, columns=[c for c in wanted if c in present])

    def count(mask) -> int:
        # sum of a boolean array = number of True; nulls are not counted
        return int(pc.sum(pc.cast(mask, pa.int64())).as_py() or 0)

    checks: dict[str, int] = {}
    if "fare_amount" in present:
        checks["negative_fare_amount"] = count(pc.less(t["fare_amount"], 0))
    if "total_amount" in present:
        checks["negative_total_amount"] = count(pc.less(t["total_amount"], 0))
    if "tip_amount" in present:
        checks["negative_tip_amount"] = count(pc.less(t["tip_amount"], 0))
    if "trip_distance" in present:
        checks["zero_trip_distance"] = count(pc.equal(t["trip_distance"], 0))
        checks["trip_distance_over_100mi"] = count(pc.greater(t["trip_distance"], 100))
    if "passenger_count" in present:
        checks["zero_passenger_count"] = count(pc.equal(t["passenger_count"], 0))
        checks["null_passenger_count"] = t["passenger_count"].null_count
    if "tpep_pickup_datetime" in present:
        pickup = t["tpep_pickup_datetime"]
        start, end = month_bounds(year, month)
        lo = pa.scalar(start, type=pickup.type)
        hi = pa.scalar(end, type=pickup.type)
        checks["pickup_before_month"] = count(pc.less(pickup, lo))
        checks["pickup_after_month"] = count(pc.greater_equal(pickup, hi))
        if "tpep_dropoff_datetime" in present:
            checks["dropoff_before_pickup"] = count(pc.less(t["tpep_dropoff_datetime"], pickup))
    return checks


# ---- 4. reproducible sample ----------------------------------------------------------
def sample_indices(total: int, size: int, seed: int) -> list[int]:
    """Same (total, size, seed) -> same row numbers, on any machine.

    random.Random(seed) is a private generator: it does not touch the global
    random state, so nothing else in the program can change the sample.
    """
    return sorted(random.Random(seed).sample(range(total), k=min(size, total)))


def take_sample(path: Path, size: int, seed: int) -> pa.Table:
    """Pick rows by global index, reading one row group at a time.

    Parquet files are split into row groups (~1M rows each for TLC). We map
    each wanted index to its row group so we never hold the full month in RAM.
    """
    pf = pq.ParquetFile(path)
    wanted = sample_indices(pf.metadata.num_rows, size, seed)
    pieces = []
    offset = 0
    for rg in range(pf.num_row_groups):
        rg_rows = pf.metadata.row_group(rg).num_rows
        lo = bisect.bisect_left(wanted, offset)
        hi = bisect.bisect_left(wanted, offset + rg_rows)
        if hi > lo:
            local = [i - offset for i in wanted[lo:hi]]
            pieces.append(pf.read_row_group(rg).take(local))
        offset += rg_rows
    if not pieces:
        return pf.schema_arrow.empty_table()
    return pa.concat_tables(pieces)


# ---- atomic writes (same idea as download.sh: temp file, then rename) -----------------
def _atomic_write(dest: Path, write_fn) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.", suffix=".tmp")
    os.close(fd)
    try:
        write_fn(tmp)
        os.replace(tmp, dest)  # atomic on the same filesystem
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_json(dest: Path, obj: dict) -> None:
    def _w(tmp):
        with open(tmp, "w") as f:
            json.dump(obj, f, indent=2)
            f.write("\n")

    _atomic_write(dest, _w)


def write_parquet(dest: Path, table: pa.Table) -> None:
    _atomic_write(dest, lambda tmp: pq.write_table(table, tmp))


# ---- report ------------------------------------------------------------------------
def print_summary(report: dict) -> None:
    """Human-readable view on stdout (logs stay on stderr)."""
    print(
        f"\nYellow trips {report['month']}  |  rows: {report['row_count']:,}"
        f"  |  row groups: {report['row_groups']}\n"
    )
    print(f"{'column':<24} {'type':<16} {'nulls':>10} {'null%':>6}  {'min':<26} {'max':<26}")
    print("-" * 112)
    for c in report["columns"]:
        print(
            f"{c['column']:<24} {c['type'][:16]:<16} {c['nulls']:>10,} {c['null_pct']:>6}  "
            f"{str(c['min'])[:26]:<26} {str(c['max'])[:26]:<26}"
        )
    print("\nData-quality checks (rows):")
    for name, n in report["quality_checks"].items():
        pct = 100 * n / report["row_count"] if report["row_count"] else 0
        print(f"  {name:<28} {n:>10,}  ({pct:.2f}%)")
    print()


def build_report(path: Path, year: int, month: int) -> dict:
    meta = pq.ParquetFile(path).metadata
    return {
        "dataset": "yellow_tripdata",
        "month": f"{year:04d}-{month:02d}",
        "source_file": str(path),
        "source_bytes": path.stat().st_size,
        "row_count": row_count_from_metadata(path),
        "row_groups": meta.num_row_groups,
        "created_by": meta.created_by,
        "columns": profile_columns(path),
        "quality_checks": quality_checks(path, year, month),
    }


# ---- CLI -------------------------------------------------------------------------------
def parse_args(argv: list[str] | None, settings: dict) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Profile one month of Yellow Taxi trips.")
    p.add_argument("--year", type=int, default=settings["month"]["year"])
    p.add_argument("--month", type=int, default=settings["month"]["month"])
    p.add_argument("--sample-size", type=int, default=settings["profile"]["sample_size"])
    p.add_argument("--seed", type=int, default=settings["profile"]["seed"])
    args = p.parse_args(argv)
    if not 1 <= args.month <= 12:
        p.error(f"--month must be 1-12, got {args.month}")
    if args.sample_size < 0:
        p.error("--sample-size must be >= 0")
    return args


def main(argv: list[str] | None = None) -> int:
    settings = load_settings()
    args = parse_args(argv, settings)
    root = data_dir(settings)
    src = trips_path(root, args.year, args.month)
    part = partition(args.year, args.month)

    log.info(f"start: year={args.year} month={args.month:02d} file={src}")
    if not src.is_file():
        log.error(f"input not found: {src} (run: scripts/download.sh {args.year} {args.month:02d})")
        return 1

    try:
        report = build_report(src, args.year, args.month)
        sample = take_sample(src, args.sample_size, args.seed)
    except (pa.ArrowInvalid, OSError) as e:
        log.error(f"cannot read {src}: {e}")
        return 1

    report["sample"] = {"rows": sample.num_rows, "seed": args.seed}
    profile_out = root / "profiles" / "yellow" / part / "profile.json"
    sample_out = root / "samples" / "yellow" / part / "sample.parquet"
    write_json(profile_out, report)
    write_parquet(sample_out, sample)

    log.info(f"rows={report['row_count']:,} columns={len(report['columns'])}")
    for name, n in report["quality_checks"].items():
        if n:
            log.warning(f"dq {name}={n:,}")
    log.info(f"wrote {profile_out}")
    log.info(f"wrote {sample_out} ({sample.num_rows:,} rows, seed={args.seed})")

    print_summary(report)
    log.info("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
