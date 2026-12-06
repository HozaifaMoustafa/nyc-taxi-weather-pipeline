# Progress log

One entry per week: date, what was built, decisions made.

## Week 2: Git/GitHub (2026-12-06)
**Built:** git repo on `main`, `.gitignore` (data, env files, venv, credentials), `.env.example`, README stub, this log, empty layout folders (`.gitkeep`).

**Decisions (made at project setup, later weeks depend on them):**
- **Location:** `~/projects/nyc-taxi-weather-pipeline` on ext4, standalone repo. The study folder is on NTFS (permission and Docker bind-mount quirks) and already inside another repo.
- **Python 3.12** pinned in `.python-version`. System Python is 3.14, but dbt-bigquery does not list 3.14 yet.
- **Paths are Hive-partitioned:** `data/raw/yellow/year=YYYY/month=MM/`, month zero-padded. Local layout will mirror GCS exactly (Week 14).
- **Month parameter:** `YEAR MONTH` everywhere (bash positional, Python `--year/--month`, Airflow data interval).
- **Config:** secrets in `.env` (gitignored, template in `.env.example`); non-secret settings in `config/settings.toml` (Week 3).
- **Log format:** `UTC-ISO-timestamp | LEVEL | component | message`, to stderr.
- **Time zone:** TLC timestamps are NYC local time; request weather with `timezone=America/New_York`.
- **Branching:** `main` stays working; one `feat/weekNN-*` branch + PR per week; conventional commits.
