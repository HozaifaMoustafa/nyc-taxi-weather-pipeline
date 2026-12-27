"""Create the catalog, schemas, tables and file storage in Databricks. Safe to rerun.

Usage: python src/setup_databricks.py
Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment.
"""

import logging
from pathlib import Path

from common.databricks import Warehouse, statements
from common.log import setup_logging

log = logging.getLogger("setup_databricks")

SETUP_SQL = Path(__file__).resolve().parents[1] / "sql" / "databricks_setup.sql"


def main():
    setup_logging()
    warehouse = Warehouse()
    for statement in statements(SETUP_SQL.read_text()):
        warehouse.run(statement)
        log.info("done: %s", " ".join(statement.split()[:6]))


if __name__ == "__main__":
    main()
