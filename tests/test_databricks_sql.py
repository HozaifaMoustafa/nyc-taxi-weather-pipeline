"""Tests for the Databricks SQL scripts with a fake warehouse. The SQL itself runs only there."""

from datetime import date

import pytest

import build_silver
import setup_databricks
from common.databricks import statements


class FakeWarehouse:
    counts = ["3557256", "720"]

    def __init__(self):
        FakeWarehouse.calls = []

    def run(self, statement, month=None):
        self.calls.append((statement, month))
        return [self.counts]


@pytest.fixture
def warehouse(monkeypatch):
    monkeypatch.setattr(build_silver, "Warehouse", FakeWarehouse)
    monkeypatch.setattr("sys.argv", ["build_silver.py", "--year", "2026", "--month", "9"])
    return FakeWarehouse


def test_comments_are_not_statements():
    assert statements("-- a; b\nSELECT 1; -- c\n\nSELECT 2;\n") == ["SELECT 1", "SELECT 2"]


def test_setup_never_replaces_anything():
    found = statements(setup_databricks.SETUP_SQL.read_text())
    assert found and all(s.startswith("CREATE ") and " IF NOT EXISTS " in s for s in found)


def test_silver_replaces_only_the_asked_month(warehouse):
    build_silver.main()
    assert {month for _, month in warehouse.calls} == {date(2026, 9, 1)}
    monthly = [s for s, _ in warehouse.calls if s.startswith("INSERT INTO")]
    assert len(monthly) == 3
    assert all("REPLACE WHERE source_month = :month" in s for s in monthly)


@pytest.mark.parametrize("counts", [["0", "720"], ["3557256", "0"]])
def test_an_empty_month_is_a_failure(warehouse, monkeypatch, counts):
    monkeypatch.setattr(warehouse, "counts", counts)
    with pytest.raises(SystemExit) as stop:
        build_silver.main()
    assert stop.value.code == 1
