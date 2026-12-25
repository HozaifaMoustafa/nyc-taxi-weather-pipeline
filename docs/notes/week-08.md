# Week 8 notes: testing and CI

**What was done:** 26 automatic tests, run by GitHub on every push. To check the tests themselves, 8 bugs were put into the code on purpose, one at a time. All 8 were caught.
**Files:** `tests/`, `.github/workflows/ci.yml`, `pyproject.toml`

## The ideas
- **Automatic test.** Code that runs your code and compares the result with what you expect.
- **Fixture.** The setup a test needs, prepared for it and cleaned up afterwards. Here: an empty test database.
- **Mock.** A stand-in for something you do not control. Our fake weather API can fail on command; the real one will not.
- **Unit and integration tests.** A unit test checks one part alone (the weather script with a fake API). An integration test checks parts together (the loader with a real Postgres).
- **Regression test.** A test written because of a bug, so the bug cannot come back unnoticed.
- **Linter (ruff).** Reads the code without running it and points out mistakes and untidy style.
- **CI (continuous integration).** A clean computer runs the linter and the tests on every push.

## Three pieces of code to understand
1. `fake_api` in `tests/test_extract_weather.py`: gives the answers we choose and counts the requests.
2. `test_trip_joins_exactly_one_weather_hour` in `tests/test_load.py`: checks the night the clocks go back.
3. `db` in `tests/conftest.py`: uses a separate database, so tests never touch the real data.

## Decisions
- The load is tested on a real Postgres, because most of its logic is SQL.
- Without Postgres, the database tests are skipped on a laptop but fail in CI. A skipped test looks too much like a passed one.
- The 26 tests use a few invented trips, not the real files, so they finish in about 3 seconds.

## What the tests do not prove
Tests check the code, not the data. If TLC publishes strange numbers tomorrow, all 26 stay green. Checking the data itself is Week 12.

The 10 questions are in the PDF: [`pdf/week-08.pdf`](pdf/week-08.pdf).
