# Progress log

One entry per week: date, what was built, decisions made.

## Week 1: Bash (2026-12-06)
**Built:** `scripts/download.sh [YEAR] [MONTH]` downloads the zone CSV and one month of yellow trips into `data/raw/` (defaults to 2026-09, the latest published month).

**How it stays safe:** `set -euo pipefail`; skips existing files; downloads to `data/.tmp/` and renames only after the HTTP status is 200 and the content passes a check (Parquet `PAR1` markers at both ends, CSV `LocationID` header); a `trap` deletes the temp file on any exit.

**Verified:** run 1 downloaded 2 files (65 MB trips + 12 KB zones, exit 0). Rerun skipped both, checksums and mtimes identical. Unpublished month (2026-10) fails cleanly with exit 1; bad month (`13`, `abc`) is rejected; `9` and `09` both work.

**Decisions / findings:**
- TLC files are ~60-67 MB per month, not 50 MB.
- A month that is not published yet returns **HTTP 403** (not 404) from CloudFront; the script treats 403 and 404 as "not published".
- Latest published month on 2026-12-06 is **2026-09** (Jun-Sep return 200, Oct returns 403).
- Bug found by testing: the first version created an empty `month=10/` folder when a download failed. Fixed by staging in `data/.tmp/` and creating the partition folder only just before the final `mv`.
- `shellcheck` is not installed (optional, `sudo apt install shellcheck`); not required for the done-when check.

## Study notes (2026-12-07)
Added `docs/weeks-1-2-summary.pdf`: what was built in Weeks 1-2, the new concepts (idempotency, atomic writes, exit codes, partitioning, PR flow), commands worth remembering, findings, how to reuse them, and a prioritised reading guide (MIT Missing Semester shell pages, crontab.guru, GitHub Hello World, plus optional practice).

## Week 3: Python profiling (2026-12-19)
**Built:** `src/profile_trips.py [--year --month --sample-size --seed]` profiles one month of yellow trips: row count from the Parquet footer, type/nulls/min/max per column, data-quality counts, and a reproducible random sample. Writes `data/profiles/yellow/year=/month=/profile.json` and `data/samples/yellow/year=/month=/sample.parquet`. Helpers in `src/common/` (`log.py`: same log line as the bash script; `config.py`: reads `config/settings.toml`, `DATA_DIR` env overrides). Python 3.12 venv via uv; pins in `requirements.txt` / `requirements-dev.txt`; ruff + pytest settings in `pyproject.toml`.

**How it stays cheap and safe:**
- Row count reads only the Parquet footer (`metadata.num_rows`), not the data.
- Columns are read one at a time (Parquet is columnar), and the sample is taken row group by row group, so the full month is never held in memory at once for those steps.
- Sample = `random.Random(seed).sample(range(n), k)`: a private generator, so the same file + seed gives the same rows. Rerun produced a byte-identical sample (same sha256).
- Outputs are written to a temp file and `os.replace`d into place (atomic, like `mv` in `download.sh`). Rerunning overwrites with identical results, so it is idempotent.
- Missing input exits 1 and prints the `download.sh` command to fix it.

**Verified:** 10 pytest tests on a hand-made Parquet file with planted bad rows (exact counts asserted, sampler checked against a plain `take`, year rollover in `month_bounds`). Real 2026-09 file: 3,876,044 rows, 21 columns, 4 row groups, about 1.5 s. Missing month (2026-10) exits 1.

**Findings on 2026-09 (inputs for the Week 12 data-quality tests):**
| Check | Rows | % |
|---|---:|---:|
| `null_passenger_count` | 1,190,413 | 30.71 |
| `zero_trip_distance` | 147,158 | 3.80 |
| `negative_total_amount` | 14,688 | 0.38 |
| `negative_fare_amount` | 14,190 | 0.37 |
| `zero_passenger_count` | 10,537 | 0.27 |
| `negative_tip_amount` | 192 | 0.00 |
| `trip_distance_over_100mi` | 125 | 0.00 |
| `pickup_after_month` / `pickup_before_month` | 19 / 3 | 0.00 |
| `dropoff_before_pickup` | 0 | 0 |

- **The 30.71% nulls are one block:** `passenger_count`, `RatecodeID`, `store_and_fwd_flag`, `congestion_surcharge` and `Airport_fee` are null on exactly the same 1,190,413 rows, and all of them have `payment_type = 0`. So it is a record type with missing metadata, not random gaps. Decision for Week 12: test "nulls only where `payment_type = 0`", not "never null".
- Outliers: pickup min `2009-01-01`, max `2026-10-07`; `trip_distance` max 232,644.8 mi; `fare_amount` from -1,800 to 9,999.7. Negative amounts look like refunds/voids: keep them in raw, flag them in staging.
- `RatecodeID` max is 99 (an "unknown" code); `VendorID` goes up to 7.
- New in the 2026 files: `cbd_congestion_fee` and `request_source` (69.3% null; values like `HV0003`, `HV0005`, `A`, `CC`). The schema drifts over time, so the checks only run on columns that exist.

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
