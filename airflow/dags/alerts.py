"""Opens a GitHub issue when a task has failed for good.

Needs GITHUB_ALERT_REPO (owner/name) and GITHUB_ALERT_TOKEN, a fine-grained token that may
only write issues in that one repository. Without them the failure is only in the log.

The repository is public, so an issue holds names and dates, never log text or settings.
"""

import json
import logging
import os
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

DBT_TARGET = Path("/tmp/dbt")


def failed_checks(month):
    """The dbt checks that failed, with the number of bad rows."""
    try:
        results = json.loads((DBT_TARGET / month / "run_results.json").read_text())["results"]
    except (OSError, ValueError, KeyError):
        return []
    bad = [r for r in results if r["status"] in ("fail", "error")]
    # unique_id looks like test.taxi_weather.fare_is_possible.1a2b3c
    return [f"{r['unique_id'].split('.')[2]} ({r.get('failures') or 0} rows)" for r in bad]


def build_issue(task_id, month, run_id):
    lines = [f"The task `{task_id}` failed for the data of **{month}**.", ""]
    checks = failed_checks(month) if task_id in ("check_data", "dbt_build") else []
    if checks:
        lines += ["Failed checks:", *[f"- `{check}`" for check in checks], ""]
    if task_id == "check_data":
        lines += ["The star schema and the dashboard table still have the last good data.", ""]
    lines += [
        "What to do: read the task log in Airflow and fix the cause. Then clear the run from the step",
        "that must be repeated. If the source file was corrected, delete the old file in data/ first.",
        "",
        f"Run: `{run_id}`",
    ]
    return {"title": f"Pipeline: {task_id} failed for {month}", "body": "\n".join(lines)}


def send_issue(issue):
    """Open the issue, unless one with the same title is already open."""
    repo, token = os.environ.get("GITHUB_ALERT_REPO"), os.environ.get("GITHUB_ALERT_TOKEN")
    if not repo or not token:
        log.warning("no GitHub alert, GITHUB_ALERT_REPO or _TOKEN is empty: %s", issue["title"])
        return
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    url = f"{api}/repos/{repo}/issues"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    try:
        with httpx.Client(headers=headers, timeout=30) as client:
            open_issues = client.get(url, params={"state": "open", "per_page": 100})
            open_issues.raise_for_status()
            if any(i["title"] == issue["title"] for i in open_issues.json()):
                log.info("GitHub issue is already open: %s", issue["title"])
                return
            client.post(url, json=issue).raise_for_status()
            log.info("GitHub issue opened: %s", issue["title"])
    except httpx.HTTPError as error:
        # A broken alert must not hide the real failure.
        log.error("GitHub alert failed: %s", type(error).__name__)
