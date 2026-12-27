"""Copy the raw files of one month to Databricks, unchanged and with the same folders.

Usage: python src/upload_raw.py --year 2026 --month 9
Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment.
Run src/setup_databricks.py once before the first upload.

Safe to rerun: a file that is already there is replaced.
Exit code: 0 done, 1 failed, 99 Databricks is not configured (Airflow then skips the step).
"""

import argparse
import logging
import os
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError

from common.log import setup_logging

log = logging.getLogger("upload_raw")

LOCAL = Path("data/raw")
VOLUME = "/Volumes/taxi_weather/raw/files"
NOT_CONFIGURED = 99


def parse_args():
    parser = argparse.ArgumentParser(description="Copy one month of raw files to Databricks.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def raw_files(year, month):
    """The month's files, relative to data/raw. The cloud uses the same paths."""
    folder = f"year={year}/month={month:02d}"
    return [
        Path("zones/taxi_zone_lookup.csv"),
        Path(f"yellow/{folder}/yellow_tripdata_{year}-{month:02d}.parquet"),
        Path(f"weather/{folder}/weather_{year}-{month:02d}.json"),
    ]


def upload(client, file):
    """Upload one file, then ask Databricks how big it is: half a file must not pass.

    One request to the documented Files API, which takes up to 5 GB. client.files.upload would
    send a big file in parts, through signed links to another server.
    """
    local, remote = LOCAL / file, f"{VOLUME}/{file.as_posix()}"
    size = local.stat().st_size
    with local.open("rb") as content:
        client.api_client.do(
            "PUT",
            f"/api/2.0/fs/files{remote}",
            query={"overwrite": "true"},
            headers={"Content-Type": "application/octet-stream"},
            data=content,
        )
    arrived = client.files.get_metadata(remote).content_length
    if arrived != size:
        raise RuntimeError(f"{remote} has {arrived} bytes, expected {size}")
    log.info("uploaded %s (%.1f MB)", remote, size / 1e6)


def main():
    setup_logging()
    args = parse_args()
    if not os.environ.get("DATABRICKS_HOST"):
        log.warning("DATABRICKS_HOST is empty, nothing uploaded")
        raise SystemExit(NOT_CONFIGURED)

    files = raw_files(args.year, args.month)
    missing = [str(LOCAL / file) for file in files if not (LOCAL / file).exists()]
    if missing:
        log.error("files not found: %s (download them first)", ", ".join(missing))
        raise SystemExit(1)

    try:
        client = WorkspaceClient()
        for file in files:
            upload(client, file)
    except (DatabricksError, RuntimeError, ValueError) as error:
        log.error("upload failed: %s", error)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
