"""Tests for the public page and the dashboard inside Databricks. No connection needed."""

import json
import re

import pytest

import export_dashboard as page
import publish_databricks_dashboard as databricks


def test_page_was_built_from_the_current_template():
    """index.html is generated: edit template.html and run export_dashboard.py."""
    built = (page.FOLDER / "index.html").read_text()
    data = re.search(r'<script id="data" type="application/json">(.*?)</script>', built, re.S)[1]
    assert built.replace(data, "__DATA__") == (page.FOLDER / "template.html").read_text()
    assert page.check(json.loads(data)) > 0


def test_data_cannot_break_out_of_the_page():
    built = page.build_page("<script>__DATA__</script>", {"zones": [["</script><b>"]]})
    assert built.count("</script>") == 1
    assert json.loads(built[len("<script>") : -len("</script>")]) == {"zones": [["</script><b>"]]}


def test_parts_with_different_totals_are_refused():
    data = {"daily": [["d", "b", 5]], "hourly": [["m", "b", 0, 1, 5]], "zones": [["m", "b", "z", 4]]}
    with pytest.raises(ValueError, match="totals differ"):
        page.check(data)


def test_text_from_databricks_becomes_numbers():
    assert [page.number(v) for v in ("12", "4.1", "Harlem", None)] == [12, 4.1, "Harlem", None]


def test_databricks_widgets_fit_the_grid_and_use_known_data():
    content = databricks.definition()
    known = {dataset["name"] for dataset in content["datasets"]}
    taken = set()
    for item in content["pages"][0]["layout"]:
        at = item["position"]
        columns = range(at["x"], at["x"] + at["width"])
        cells = {(x, y) for x in columns for y in range(at["y"], at["y"] + at["height"])}
        assert at["x"] + at["width"] <= 6
        assert not cells & taken, f"{item['widget']['name']} covers another widget"
        taken |= cells
        for query in item["widget"]["queries"]:
            assert query["query"]["datasetName"] in known


def test_databricks_charts_only_use_fields_they_ask_for():
    for item in databricks.definition()["pages"][0]["layout"]:
        asked = {f["name"] for q in item["widget"]["queries"] for f in q["query"]["fields"]}
        used = set(re.findall(r'"fieldName": "(\w+)"', json.dumps(item["widget"]["spec"])))
        assert used and used <= asked
