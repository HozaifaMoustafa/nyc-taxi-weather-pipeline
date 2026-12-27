"""Checks the GitHub alert with a fake GitHub. No issue is really opened."""

import json

import httpx
import pytest

import alerts


@pytest.fixture
def github(monkeypatch):
    """A fake GitHub that remembers the issues it was asked to open."""
    issues, real_client = [], httpx.Client
    state = {"status": 201}

    def handler(request):
        assert request.url.path == "/repos/me/project/issues"
        assert request.headers["Authorization"] == "Bearer secret-token"
        if request.method == "GET":
            return httpx.Response(200, json=issues)
        if state["status"] == 201:
            issues.append(json.loads(request.content))
        return httpx.Response(state["status"], json={})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "Client", lambda **options: real_client(transport=transport, **options))
    monkeypatch.setenv("GITHUB_ALERT_REPO", "me/project")
    monkeypatch.setenv("GITHUB_ALERT_TOKEN", "secret-token")
    return issues, state


@pytest.fixture
def dbt_results(monkeypatch, tmp_path):
    monkeypatch.setattr(alerts, "DBT_TARGET", tmp_path)
    folder = tmp_path / "2026-09" / "check_data"
    folder.mkdir(parents=True)
    results = [
        {"unique_id": "test.taxi_weather.pickup_zone_exists.abc", "status": "fail", "failures": 3},
        {"unique_id": "test.taxi_weather.tip_is_possible.def", "status": "pass", "failures": 0},
    ]
    (folder / "run_results.json").write_text(json.dumps({"results": results}))


def test_issue_names_the_failed_check(dbt_results):
    issue = alerts.build_issue("check_data", "2026-09", "run-1")
    assert issue["title"] == "Pipeline: check_data failed for 2026-09"
    assert "pickup_zone_exists (3 rows)" in issue["body"]
    assert "tip_is_possible" not in issue["body"]
    assert "last good data" in issue["body"]


def test_issue_without_dbt_results():
    body = alerts.build_issue("download_trips", "2026-09", "run-1")["body"]
    assert "download_trips" in body and "Failed checks" not in body


def test_same_failure_opens_one_issue(github):
    issues, _ = github
    alerts.send_issue({"title": "Pipeline: load failed for 2026-09", "body": ""})
    alerts.send_issue({"title": "Pipeline: load failed for 2026-09", "body": ""})
    alerts.send_issue({"title": "Pipeline: load failed for 2026-10", "body": ""})
    assert len(issues) == 2


def test_without_a_token_nothing_is_sent(github, monkeypatch, caplog):
    issues, _ = github
    monkeypatch.setenv("GITHUB_ALERT_TOKEN", "")
    alerts.send_issue({"title": "x", "body": ""})
    assert issues == []


def test_a_broken_alert_does_not_crash_and_hides_the_token(github, caplog):
    _, state = github
    state["status"] = 403
    alerts.send_issue({"title": "x", "body": ""})
    assert "secret-token" not in caplog.text
