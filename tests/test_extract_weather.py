"""Tests for src/extract_weather.py. No internet: a fake API gives the answers."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

import extract_weather as weather


def make_response(start, end):
    """What the API would send for these hours, with a value for every variable."""
    hours = int((end - start).total_seconds() // 3600)
    times = [(start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(hours)]
    return {"hourly": {"time": times} | {name: [1] * hours for name in weather.VARIABLES}}


@pytest.fixture
def fake_api(monkeypatch):
    """Replace the network. Returns a function that sets the answers and records the requests."""
    monkeypatch.setattr(weather.fetch.retry, "sleep", lambda seconds: None)  # do not really wait
    real_client = httpx.Client

    def set_answers(*answers):
        requests = []

        def handler(request):
            answer = answers[min(len(requests), len(answers) - 1)]  # the last answer repeats
            requests.append(request)
            if isinstance(answer, Exception):
                raise answer
            return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)

        transport = httpx.MockTransport(handler)
        monkeypatch.setattr(httpx, "Client", lambda **options: real_client(transport=transport))
        return requests

    return set_answers


def run(monkeypatch, tmp_path, month=9):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["extract_weather.py", "--year", "2026", "--month", str(month)])
    weather.main()


SEPTEMBER = weather.month_range_utc(2026, 9)
SAVED = "data/raw/weather/year=2026/month=09/weather_2026-09.json"


@pytest.mark.parametrize(
    ("month", "first_hour_utc", "hours"),
    [
        (1, 5, 744),
        (3, 5, 743),  # clocks go forward: one hour does not exist
        (9, 4, 720),
        (11, 4, 721),  # clocks go back: one hour happens twice
        (12, 5, 744),  # the end is in the next year
    ],
)
def test_month_range_follows_the_new_york_clock(month, first_hour_utc, hours):
    start, end = weather.month_range_utc(2026, month)
    assert start == datetime(2026, month, 1, first_hour_utc, tzinfo=UTC)
    assert (end - start) == timedelta(hours=hours)


def test_asks_for_utc_and_saves_the_raw_answer(fake_api, monkeypatch, tmp_path):
    """Guards the Week 6 bug: New York time from the API was one hour off."""
    answer = make_response(*SEPTEMBER)
    requests = fake_api(answer)
    run(monkeypatch, tmp_path)
    assert requests[0].url.params["timezone"] == "GMT"
    assert json.loads((tmp_path / SAVED).read_text()) == answer


def test_second_run_does_not_call_the_api(fake_api, monkeypatch, tmp_path):
    requests = fake_api(make_response(*SEPTEMBER))
    run(monkeypatch, tmp_path)
    run(monkeypatch, tmp_path)
    assert len(requests) == 1


def test_temporary_errors_are_retried(fake_api, monkeypatch, tmp_path):
    requests = fake_api(
        httpx.Response(503), httpx.Response(429), httpx.ReadTimeout("slow"), make_response(*SEPTEMBER)
    )
    run(monkeypatch, tmp_path)
    assert len(requests) == 4
    assert (tmp_path / SAVED).exists()


@pytest.mark.parametrize(("status", "calls"), [(400, 1), (500, 5)])
def test_failure_exits_1_and_saves_nothing(fake_api, monkeypatch, tmp_path, status, calls):
    """A 400 is our mistake, so one try. A 500 gets five tries, then we give up."""
    requests = fake_api(httpx.Response(status))
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch, tmp_path)
    assert stop.value.code == 1
    assert len(requests) == calls
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("problem", ["missing hour", "empty value"])
def test_incomplete_month_is_not_saved(fake_api, monkeypatch, tmp_path, problem):
    """The API can say 200 and still leave a gap."""
    answer = make_response(*SEPTEMBER)
    if problem == "missing hour":
        for values in answer["hourly"].values():
            del values[100]
    else:
        answer["hourly"]["rain"][100] = None
    fake_api(answer)
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch, tmp_path)
    assert stop.value.code == 1
    assert not (tmp_path / "data").exists()
