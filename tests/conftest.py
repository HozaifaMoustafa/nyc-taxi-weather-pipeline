"""Fixtures shared by the tests."""

import os
from pathlib import Path

import psycopg
import pytest

from fake_files import write_weather

REPO = Path(__file__).resolve().parents[1]
TEST_DB = "taxi_test"


@pytest.fixture
def db(monkeypatch):
    """A connection to an empty test database. The real one is never touched.

    Without Postgres the database tests are skipped on a laptop, but fail in CI:
    there, a skipped test would look like a passed one.
    """
    try:
        admin = psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=os.environ.get("POSTGRES_PORT", "5432"),
            user=os.environ.get("POSTGRES_USER", "taxi"),
            password=os.environ.get("POSTGRES_PASSWORD", ""),
            dbname=os.environ.get("POSTGRES_DB", "taxi"),
            autocommit=True,
            connect_timeout=5,
        )
    except psycopg.OperationalError:
        if os.environ.get("CI"):
            raise
        pytest.skip("Postgres is not running (docker compose up -d --wait postgres)")

    with admin:
        admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        admin.execute(f"CREATE DATABASE {TEST_DB}")
        monkeypatch.setenv("POSTGRES_DB", TEST_DB)  # load.py now connects here

        password = os.environ.get("POSTGRES_PASSWORD", "")
        with psycopg.connect(admin.info.dsn, password=password, dbname=TEST_DB, autocommit=True) as conn:
            yield conn
        admin.execute(f"DROP DATABASE {TEST_DB} WITH (FORCE)")


@pytest.fixture
def project(db, tmp_path, monkeypatch):
    """A small copy of the project folder: real SQL files, fake data."""
    (tmp_path / "sql").symlink_to(REPO / "sql")
    zones = tmp_path / "data/raw/zones/taxi_zone_lookup.csv"
    zones.parent.mkdir(parents=True)
    zones.write_text('"LocationID","Borough","Zone","service_zone"\n1,"EWR","Newark","EWR"\n2,"Queens","JFK","X"\n')
    write_weather(tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path
