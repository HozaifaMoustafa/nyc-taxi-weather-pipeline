"""Download one month of hourly New York weather from the Open-Meteo archive API.

Usage:  python src/extract_weather.py --year 2026 --month 9
Writes: data/raw/weather/year=2026/month=09/weather_2026-09.json (the raw response)

Times are requested in UTC on purpose. With timezone=America/New_York the API used
the winter offset (GMT-5) for September, so every hour was one hour off.
Convert to New York time when joining to trips (Week 7).
"""

import argparse
import json
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from common.log import setup_logging

log = logging.getLogger("extract_weather")

API_URL = "https://archive-api.open-meteo.com/v1/archive"
NEW_YORK = ZoneInfo("America/New_York")
CENTRAL_PARK = {"latitude": 40.7794, "longitude": -73.9692}  # one point for the whole city
VARIABLES = ["temperature_2m", "precipitation", "rain", "snowfall", "wind_speed_10m", "weather_code"]


def parse_args():
    parser = argparse.ArgumentParser(description="Download one month of hourly weather.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=9, choices=range(1, 13))
    return parser.parse_args()


def month_range_utc(year, month):
    """First hour of the New York month and of the next one, both in UTC."""
    start = datetime(year, month, 1, tzinfo=NEW_YORK)
    end = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=NEW_YORK)
    return start.astimezone(UTC), end.astimezone(UTC)


def is_temporary(error):
    """Retry network problems, rate limits (429) and server errors (5xx) only.

    Other 4xx codes mean our request is wrong, so sending it again cannot help.
    """
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code == 429 or error.response.status_code >= 500
    return isinstance(error, httpx.TransportError)  # includes timeouts


@retry(
    retry=retry_if_exception(is_temporary),
    wait=wait_exponential_jitter(initial=1, max=30),  # about 1, 2, 4, 8 s plus a random bit
    stop=stop_after_attempt(5),
    before_sleep=before_sleep_log(log, logging.WARNING),
    reraise=True,
)
def fetch(client, params):
    response = client.get(API_URL, params=params)
    response.raise_for_status()
    return response.json()


def check_complete(data, start, end):
    """Every hour of the month must be there, with a value for every variable."""
    hourly = data["hourly"]
    row_of = {datetime.fromisoformat(t).replace(tzinfo=UTC): i for i, t in enumerate(hourly["time"])}
    hours = [start + timedelta(hours=h) for h in range(int((end - start).total_seconds() // 3600))]
    for name in VARIABLES:
        missing = sum(1 for h in hours if h not in row_of or hourly[name][row_of[h]] is None)
        if missing:
            raise ValueError(f"{name} is missing for {missing} of {len(hours)} hours")
    return len(hours)


def save(data, out):
    """Write to a temp file, then rename, so a half-written file is never visible."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, out)


def main():
    setup_logging()
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parse_args()
    month = f"{args.month:02d}"  # 9 -> 09
    out = Path(f"data/raw/weather/year={args.year}/month={month}/weather_{args.year}-{month}.json")
    if out.exists():
        log.info("SKIP already exists: %s", out)
        return

    start, end = month_range_utc(args.year, args.month)
    params = CENTRAL_PARK | {
        "start_date": start.date().isoformat(),
        "end_date": end.date().isoformat(),
        "hourly": ",".join(VARIABLES),
        "timezone": "GMT",
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(30, connect=10)) as client:
            data = fetch(client, params)
        hours = check_complete(data, start, end)
    except httpx.HTTPStatusError as error:
        log.error("HTTP %d: %s", error.response.status_code, error.response.text[:200])
        raise SystemExit(1) from error
    except (httpx.TransportError, ValueError) as error:
        log.error("weather for %d-%s not saved: %s", args.year, month, error)
        raise SystemExit(1) from error

    save(data, out)
    log.info("saved %d hours: %s", hours, out)


if __name__ == "__main__":
    main()
