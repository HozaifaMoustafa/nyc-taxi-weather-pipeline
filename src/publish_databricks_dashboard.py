"""Create or update the dashboard inside Databricks, and publish it.

Usage: python src/publish_databricks_dashboard.py
Needs DATABRICKS_HOST and DATABRICKS_TOKEN.
The dashboard is found by its name: running this again updates it instead of adding a copy.
"""

import json
import logging

from databricks.sdk.service.dashboards import Dashboard

from common.databricks import Warehouse
from common.log import setup_logging

log = logging.getLogger("publish_databricks_dashboard")

NAME = "NYC taxi trips and weather"
FOLDER = "/Workspace/Shared/taxi_weather"
GOLD = "taxi_weather.gold"

DATASETS = {
    "demand": f"""
SELECT CAST(hour_local AS DATE) AS day, hour_of_day, borough, zone_name,
       CASE WHEN is_weekend THEN 'Weekend' ELSE 'Monday to Friday' END AS day_type,
       trips, trips_with_fare, fares, card_fares, card_tips
FROM {GOLD}.mart_hourly_demand_weather""",
    "effect": f"""
SELECT initcap(weather) AS weather, hours, change_pct, low_pct, high_pct
FROM {GOLD}.weather_effect WHERE month = 'all'""",
}
DAYS = "COUNT(DISTINCT `day`)"
ASSOCIATIVE = "COUNT_IF(`associative_filter_predicate_group`)"  # added by Databricks for its filters


def field(name, expression):
    return {"name": name, "expression": expression}


def widget(name, dataset, fields, spec, title, note=""):
    frame = {"showTitle": True, "title": title, "showDescription": bool(note), "description": note}
    query = {"datasetName": dataset, "fields": fields, "disaggregated": False}
    return {
        "name": name,
        "queries": [{"name": "main_query", "query": query}],
        "spec": spec | {"frame": frame},
    }


def counter(name, title, expression, style):
    encoding = {"fieldName": "value", "displayName": title, "format": style}
    spec = {"version": 2, "widgetType": "counter", "encodings": {"value": encoding}}
    return widget(name, "demand", [field("value", expression)], spec, title)


def chart(kind, name, title, note, x, y, color=None, sort=None):
    """x, y and color are (field name, expression, label)."""
    x_scale = {"type": "temporal" if x[0] == "day" else "categorical"}
    if sort:
        x_scale["sort"] = {"by": sort}
    encodings = {
        "x": {"fieldName": x[0], "displayName": x[2], "scale": x_scale},
        "y": {"fieldName": y[0], "displayName": y[2], "scale": {"type": "quantitative"}},
    }
    fields = [field(x[0], x[1]), field(y[0], y[1])]
    if color:
        encodings["color"] = {
            "fieldName": color[0],
            "displayName": color[2],
            "scale": {"type": "categorical"},
        }
        fields.append(field(color[0], color[1]))
    return widget(
        name, "demand", fields, {"version": 3, "widgetType": kind, "encodings": encodings}, title, note
    )


def date_filter():
    query = {"datasetName": "demand", "fields": [field("day", "`day`")], "disaggregated": False}
    encodings = {"fields": [{"fieldName": "day", "displayName": "Day", "queryName": "days"}]}
    return {
        "name": "filter_day",
        "queries": [{"name": "days", "query": query}],
        "spec": {
            "version": 2,
            "widgetType": "filter-date-range-picker",
            "encodings": encodings,
            "frame": {"showTitle": True, "title": "Period"},
        },
    }


def borough_filter():
    fields = [
        field("borough", "`borough`"),
        field("borough_associativity", ASSOCIATIVE),
    ]
    query = {"datasetName": "demand", "fields": fields, "disaggregated": False}
    encodings = {"fields": [{"fieldName": "borough", "displayName": "Borough", "queryName": "boroughs"}]}
    return {
        "name": "filter_borough",
        "queries": [{"name": "boroughs", "query": query}],
        "spec": {
            "version": 2,
            "widgetType": "filter-multi-select",
            "encodings": encodings,
            "frame": {"showTitle": True, "title": "Picked up in"},
        },
    }


def effect_table():
    columns = [
        ("weather", "Weather", "string"),
        ("hours", "Hours", "integer"),
        ("change_pct", "Change in rides, %", "float"),
        ("low_pct", "Could be as low as, %", "float"),
        ("high_pct", "Could be as high as, %", "float"),
    ]
    shown = [
        {"fieldName": name, "displayName": label, "title": label, "type": kind}
        for name, label, kind in columns
    ]
    query = {
        "datasetName": "effect",
        "fields": [field(name, f"`{name}`") for name, _, _ in columns],
        "disaggregated": True,
    }
    note = "Whole year and city, against dry hours of the same month, weekday and hour. Not filtered."
    return {
        "name": "effect",
        "queries": [{"name": "main_query", "query": query}],
        "spec": {
            "version": 1,
            "widgetType": "table",
            "encodings": {"columns": shown},
            "frame": {
                "showTitle": True,
                "title": "Does weather change it?",
                "showDescription": True,
                "description": note,
            },
        },
    }


def layout():
    """(widget, x, y, width, height) on a grid of 6 columns."""
    count = {"type": "number-plain", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 1}}
    whole = {"type": "number-plain", "decimalPlaces": {"type": "exact", "places": 0}}
    money = {
        "type": "number-currency",
        "currencyCode": "USD",
        "decimalPlaces": {"type": "exact", "places": 2},
    }
    share = {"type": "number-percent", "decimalPlaces": {"type": "exact", "places": 1}}
    rides = ("rides", "SUM(`trips`)", "Rides")
    per_day = ("rides", f"SUM(`trips`) / {DAYS}", "Rides per day")
    return [
        (date_filter(), 0, 0, 3, 2),
        (borough_filter(), 3, 0, 3, 2),
        (counter("rides", "Rides", "SUM(`trips`)", count), 0, 2, 1, 3),
        (counter("per_day", "Rides per day", per_day[1], whole), 1, 2, 2, 3),
        (counter("fare", "Average fare", "SUM(`fares`) / SUM(`trips_with_fare`)", money), 3, 2, 1, 3),
        (counter("tip", "Card tip, % of fare", "SUM(`card_tips`) / SUM(`card_fares`)", share), 4, 2, 2, 3),
        (chart("line", "daily", "Rides per day", "", ("day", "`day`", "Day"), rides), 0, 5, 6, 7),
        (
            chart(
                "line",
                "hours",
                "When people ride",
                "Average rides in each hour of the day",
                ("hour_of_day", "`hour_of_day`", "Hour"),
                per_day,
                ("day_type", "`day_type`", "Day"),
            ),
            0, 12, 3, 8,
        ),
        (
            chart(
                "bar",
                "boroughs",
                "Where they start",
                "Rides per day",
                ("borough", "`borough`", "Borough"),
                per_day,
                sort="y-reversed",
            ),
            3, 12, 3, 8,
        ),
        (effect_table(), 0, 20, 6, 5),
    ]  # fmt: skip


def definition():
    placed = [
        {"widget": item, "position": {"x": x, "y": y, "width": width, "height": height}}
        for item, x, y, width, height in layout()
    ]
    datasets = [
        {"name": name, "displayName": name, "queryLines": [line + "\n" for line in sql.strip().splitlines()]}
        for name, sql in DATASETS.items()
    ]
    page = {
        "name": "main",
        "displayName": "Rides and weather",
        "layout": placed,
        "pageType": "PAGE_TYPE_CANVAS",
    }
    return {"datasets": datasets, "pages": [page]}


def main():
    setup_logging()
    warehouse = Warehouse()
    for sql in DATASETS.values():
        warehouse.run(f"SELECT * FROM ({sql}) LIMIT 1")  # a broken query fails here, not on the screen
    api = warehouse.client.lakeview
    content = json.dumps(definition())
    existing = next((d for d in api.list() if d.display_name == NAME), None)
    if existing:
        current = api.get(existing.dashboard_id)
        change = Dashboard(
            display_name=NAME, serialized_dashboard=content, etag=current.etag, warehouse_id=warehouse.id
        )
        saved = api.update(existing.dashboard_id, change)
    else:
        new = Dashboard(
            display_name=NAME, serialized_dashboard=content, parent_path=FOLDER, warehouse_id=warehouse.id
        )
        saved = api.create(new)
    # The viewer's own rights are used, so publishing gives nobody new access to the data.
    api.publish(saved.dashboard_id, embed_credentials=False, warehouse_id=warehouse.id)
    host = warehouse.client.config.host.rstrip("/")
    log.info("published: %s/dashboardsv3/%s/published", host, saved.dashboard_id)


if __name__ == "__main__":
    main()
