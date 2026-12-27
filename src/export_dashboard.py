"""Write the public dashboard page from the gold tables in Databricks.

Usage: python src/export_dashboard.py
Needs DATABRICKS_HOST and DATABRICKS_TOKEN.
Reads:  docs/dashboard/template.html
Writes: docs/dashboard/index.html, the template with the numbers inside. It holds only totals
        per day, hour and zone, so the page needs no server and no key.
"""

import json
import logging
from pathlib import Path

from common.databricks import Warehouse
from common.log import setup_logging

log = logging.getLogger("export_dashboard")

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "dashboard"
MART = "taxi_weather.gold.mart_hourly_demand_weather"
BOROUGHS = ["Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island", "Other"]
BOROUGH = f"CASE WHEN borough IN {tuple(BOROUGHS[:-1])} THEN borough ELSE 'Other' END"

QUERIES = {
    # day, borough, trips, trips with a fare, fares, card fares, card tips
    "daily": f"""
        SELECT date_format(hour_local, 'yyyy-MM-dd'), {BOROUGH}, sum(trips), sum(trips_with_fare),
               round(sum(fares)), round(sum(card_fares)), round(sum(card_tips))
        FROM {MART} GROUP BY 1, 2 ORDER BY 1, 2""",
    # month, borough, weekend, hour, trips
    "hourly": f"""
        SELECT date_format(hour_local, 'yyyy-MM'), {BOROUGH}, CAST(is_weekend AS INT), hour_of_day, sum(trips)
        FROM {MART} GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""",
    # month, borough, zone, trips
    "zones": f"""
        SELECT date_format(hour_local, 'yyyy-MM'), {BOROUGH}, zone_name, sum(trips)
        FROM {MART} GROUP BY 1, 2, 3 HAVING sum(trips) > 0 ORDER BY 1, 2, 4 DESC""",
    # weather, month, hours, change, low, high
    "effect": "SELECT * FROM taxi_weather.gold.weather_effect ORDER BY weather, month",
}


def number(value):
    """Databricks sends every value as text. Turn the numbers back into numbers."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return value
    return int(result) if result.is_integer() else result


def build_page(template, data):
    # "</" would end the script element early if it ever appeared in a zone name.
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    if template.count("__DATA__") != 1:
        raise ValueError("the template must contain __DATA__ exactly once")
    return template.replace("__DATA__", text)


def check(data):
    """All parts must describe the same trips, or the page would contradict itself."""
    totals = {
        "daily": sum(row[2] for row in data["daily"]),
        "hourly": sum(row[4] for row in data["hourly"]),
        "zones": sum(row[3] for row in data["zones"]),
    }
    if len(set(totals.values())) != 1 or not totals["daily"]:
        raise ValueError(f"totals differ: {totals}")
    return totals["daily"]


def main():
    setup_logging()
    warehouse = Warehouse()
    data = {name: [[number(v) for v in row] for row in warehouse.run(sql)] for name, sql in QUERIES.items()}
    trips = check(data)
    page = build_page((FOLDER / "template.html").read_text(), data)
    (FOLDER / "index.html").write_text(page)
    log.info("page written: %d trips, %.0f KB", trips, len(page.encode()) / 1000)


if __name__ == "__main__":
    main()
