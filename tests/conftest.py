"""Fixtures shared by the tests."""

import os

import psycopg
import pytest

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
