# Week 14 notes: the data lake

**What was done:** a data lake in Databricks with two layers. The raw files of three months became clean tables with 9,924,303 trips, equal to our own database to the cent.
**Files:** `sql/databricks_setup.sql`, `sql/databricks_silver.sql`, `src/build_silver.py`, `src/compare_formats.py`

## The ideas
- **Data lake.** A place for files of any kind, kept cheaply, with tables on top.
- **Bronze, silver, gold.** Three layers. Bronze is what the source sent. Silver is checked and tidy. Gold answers questions. In Weeks 7 to 10 we called them raw, clean and the star schema.
- **Row or column.** CSV stores trip after trip, like lines in a book. Parquet stores column after column. To average the fares, Parquet reads only the fares.
- **Compression.** Values in one column look alike, so they shrink well.
- **Partition.** Folders like `year=2026/month=09/`. A question about September opens only September.
- **Delta table.** Parquet files plus a logbook of every change. The logbook gives safe replacement of a month and a history. Apache Iceberg is the other well-known format with the same idea, used by many tools; we tested that Databricks can create it too.

## CSV against Parquet (September 2026, 3,876,044 trips, 21 columns)
| Format | Size | Read one column | Read everything |
|---|---:|---:|---:|
| CSV | 441 MB | 279 ms | 774 ms |
| CSV, gzip | 75 MB | 1,059 ms | 1,180 ms |
| Parquet, snappy | 81 MB | 13 ms | 145 ms |
| Parquet, zstd | 66 MB | 17 ms | 163 ms |

Parquet reads one column about 20 times faster than CSV. A zipped CSV is as small as Parquet, but it has to be unpacked from the start every time. Repeat it with `python src/compare_formats.py`; the times depend on the computer.

## Two systems, one question, two answers
On 1 November 2026, 1 am happens twice in New York. Asked for the UTC time, Postgres took the second one (06:00) and Databricks the first (05:00). Both are allowed. But our two copies would have joined that hour to different weather, and only in winter. The SQL now takes the second one in both.

So: when a pipeline moves to a new system, compare results, not only code. And compare sums, not only counts.

## Three pieces of code to understand
1. `REPLACE WHERE source_month = :month` in `sql/databricks_silver.sql`: swaps one month in one step.
2. The `CASE` in the same file: the hour that happens twice.
3. `read_parquet` in `src/compare_formats.py`: asks for one column.

The 10 questions are in the PDF: [`pdf/week-14.pdf`](pdf/week-14.pdf).
