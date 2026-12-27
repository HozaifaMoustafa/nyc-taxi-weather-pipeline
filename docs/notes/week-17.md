# Week 17 notes: dashboards

**What was done:** two dashboards from the same tables. A public page that anyone can open on a phone, and a dashboard inside Databricks for people with an account.
**Files:** `docs/dashboard/template.html`, `src/export_dashboard.py`, `src/publish_databricks_dashboard.py`, `tests/test_dashboard.py`

## The ideas
- **KPI.** A number somebody watches because it helps them decide. Four are enough: rides, rides per day, average fare, card tip.
- **Start with the answer.** The first thing on the page is the answer to the project question. Exploring comes after it.
- **One chart, one question.** When do people ride? Lines over the hours. Where do they start? Bars, sorted. How sure are we? A dot with a range.
- **Show the doubt.** The answer has its range beside it, and the page says "probably".
- **Same scale for everyone.** Bars and lines start at zero, so a small change does not look big.
- **Colour has a job.** One blue for the data. A second colour only where two things are compared, checked for colour-blind readers.

## Why two dashboards
| | Public page | Inside Databricks |
|---|---|---|
| Who can see it | Anyone with the link | People with access to the workspace |
| Data | Totals of one export | Always the current tables |
| Good for | Showing the project | Daily work in a team |

The public page holds only totals per day, hour and zone. It has no key and asks no server. To update it, run `python src/export_dashboard.py` and commit the page.

## What the data shows
- Weekday rides rise steeply from 6 am. Weekend nights are busy: around midnight there are almost three times as many rides as on weekdays.
- The quietest day was 23 February 2026, with 22,842 rides. A normal day has about 119,000. About 22 cm of snow fell on 22 and 23 February.
- Rain, month by month: the answer jumps from -9% to +20%. This is why the first two months misled us.

## Check before you share
The page refuses to build if its parts describe different numbers of trips. Rides, average fare and card tip are equal on the page and in Databricks.

## Three pieces of code to understand
1. `check` in `src/export_dashboard.py`: all parts must add up to the same trips.
2. `ranges` in `docs/dashboard/template.html`: draws a dot with its range.
3. `main` in `src/publish_databricks_dashboard.py`: updates the dashboard instead of adding a copy.

The 10 questions are in the PDF: [`pdf/week-17.pdf`](pdf/week-17.pdf).
