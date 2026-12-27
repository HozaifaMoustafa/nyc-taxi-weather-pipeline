"""Run SQL files on the SQL warehouse of a Databricks workspace.

Needs DATABRICKS_HOST and DATABRICKS_TOKEN in the environment.
"""

import re
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementParameterListItem, StatementState


def statements(text):
    """Split a simple SQL file into statements, without its comments."""
    text = re.sub(r"--.*", "", text)
    return [part.strip() for part in text.split(";") if part.strip()]


class Warehouse:
    def __init__(self):
        self.client = WorkspaceClient()
        warehouse = next(iter(self.client.warehouses.list()), None)  # Free Edition has exactly one
        if warehouse is None:
            raise RuntimeError("this workspace has no SQL warehouse")
        self.id = warehouse.id

    def run(self, statement, month=None):
        """Run one statement and return its rows. :month in the SQL becomes a date."""
        api = self.client.statement_execution
        parameters = None
        if month and ":month" in statement:
            parameters = [StatementParameterListItem(name="month", value=month.isoformat(), type="DATE")]
        result = api.execute_statement(statement, self.id, parameters=parameters, wait_timeout="50s")
        while result.status.state in (StatementState.PENDING, StatementState.RUNNING):
            time.sleep(2)  # the warehouse sleeps when unused and needs a moment to wake up
            result = api.get_statement(result.statement_id)
        if result.status.state != StatementState.SUCCEEDED:
            error = result.status.error
            raise RuntimeError(f"{statement[:60]}...: {error.message if error else result.status.state}")
        return result.result.data_array or [] if result.result else []
