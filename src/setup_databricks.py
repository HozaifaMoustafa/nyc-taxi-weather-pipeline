"""Create the catalog, schema and file storage in Databricks. Run once; safe to rerun.

Usage: python src/setup_databricks.py
Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment.
"""

import logging
import time
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

from common.log import setup_logging

log = logging.getLogger("setup_databricks")

SETUP_SQL = Path(__file__).resolve().parents[1] / "sql" / "databricks_setup.sql"


def statements(text):
    """Split a simple SQL file into statements, without its comment lines."""
    lines = [line for line in text.splitlines() if not line.startswith("--")]
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def run(client, warehouse_id, statement):
    result = client.statement_execution.execute_statement(statement, warehouse_id, wait_timeout="50s")
    while result.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)  # the warehouse sleeps when unused and needs a moment to wake up
        result = client.statement_execution.get_statement(result.statement_id)
    if result.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"{statement}: {result.status.error.message}")


def main():
    setup_logging()
    client = WorkspaceClient()
    warehouse = next(iter(client.warehouses.list()), None)  # Free Edition has exactly one
    if warehouse is None:
        log.error("this workspace has no SQL warehouse")
        raise SystemExit(1)
    for statement in statements(SETUP_SQL.read_text()):
        run(client, warehouse.id, statement)
        log.info("done: %s", statement.split(" COMMENT")[0])


if __name__ == "__main__":
    main()
