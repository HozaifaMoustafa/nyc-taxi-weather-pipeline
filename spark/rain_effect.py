"""PySpark job: how much do rain and snow change the number of taxi trips?

Runs on Databricks (src/run_spark_job.py sends it there) and, for the tests, on a laptop.

1. Count the trips of every zone and hour, and keep them as Parquet, one folder per month.
2. Compare rainy and snowy hours with dry hours of the same month, weekday and hour.
3. Repeat step 2 on 1,000 random selections of days. If the answer jumps around, we do not
   really know it. This is called a bootstrap.
"""

import argparse

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

SILVER = "taxi_weather.silver"
REPLICAS = 1000
SLOT = ["month", "weekday", "hour"]


def hourly_zone_demand(trips: DataFrame) -> DataFrame:
    return trips.groupBy("source_month", "pickup_hour_utc", "pu_location_id").agg(
        F.count("*").alias("trips"), F.sum("fare_amount").alias("fares")
    )


def city_hours(demand: DataFrame, weather: DataFrame) -> DataFrame:
    """One row per hour of the year, with the trips of the whole city and the kind of weather."""
    trips = demand.groupBy("pickup_hour_utc").agg(F.sum("trips").alias("trips"))
    local = F.from_utc_timestamp("hour_utc", "America/New_York")
    kind = (
        F.when(F.col("snowfall_cm") > 0, "snow")
        .when(F.col("precipitation_mm") >= 0.5, "rain")
        .when(F.col("precipitation_mm") < 0.1, "dry")
        .otherwise("drizzle")  # too little to call it rain, too much to call it dry
    )
    return weather.join(trips, weather.hour_utc == trips.pickup_hour_utc, "left").select(
        F.to_date(local).alias("day"),
        F.date_format(local, "yyyy-MM").alias("month"),
        F.weekday(local).alias("weekday"),
        F.hour(local).alias("hour"),
        kind.alias("weather"),
        F.coalesce("trips", F.lit(0)).alias("trips"),
    )


def with_replicas(hours: DataFrame, replicas: int) -> DataFrame:
    """Copy the year for every replica and give each day a random weight: 0, 1, 2, ... times.

    Replica 0 is the real year. The random number comes from a hash of the day, so the
    result is the same on every computer and in every run.
    """
    spark = hours.sparkSession
    uniform = F.pmod(F.xxhash64("day", "replica"), F.lit(1_000_000)) / 1_000_000
    # Poisson(1): the usual weights for a bootstrap on big data.
    limits = [0.367879, 0.735759, 0.919699, 0.981012, 0.996340, 0.999406]
    poisson = F.lit(len(limits))
    for times, below in reversed(list(enumerate(limits))):
        poisson = F.when(uniform < below, times).otherwise(poisson)
    weight = F.when(F.col("replica") == 0, 1).otherwise(poisson)
    copies = hours.crossJoin(spark.range(replicas + 1).withColumnRenamed("id", "replica"))
    return copies.withColumn("weight", weight).filter("weight > 0")


def effects(hours: DataFrame, replicas: int = REPLICAS) -> DataFrame:
    """The change in percent for every month and the whole year, with a 95% range."""
    copies = with_replicas(hours, replicas)
    weighted = F.sum(F.col("trips") * F.col("weight"))
    normal = (
        copies.filter("weather = 'dry'")
        .groupBy("replica", *SLOT)
        .agg((weighted / F.sum("weight")).alias("normal_trips"))
    )
    per_replica = (
        copies.filter("weather in ('rain', 'snow')")
        .join(normal, ["replica", *SLOT])  # hours without a dry partner drop out
        .rollup("replica", "weather", "month")
        .agg(
            weighted.alias("trips"),
            F.sum(F.col("normal_trips") * F.col("weight")).alias("normal"),
            F.sum("weight").alias("hours"),
        )
        .filter("weather is not null")
        .withColumn("change_pct", 100 * (F.col("trips") / F.col("normal") - 1))
        .fillna("all", ["month"])
    )
    real = F.col("replica") == 0
    return (
        per_replica.groupBy("weather", "month")
        .agg(
            F.max(F.when(real, F.col("hours"))).alias("hours"),
            F.round(F.max(F.when(real, F.col("change_pct"))), 1).alias("change_pct"),
            F.round(F.percentile(F.when(~real, F.col("change_pct")), F.lit(0.025)), 1).alias("low_pct"),
            F.round(F.percentile(F.when(~real, F.col("change_pct")), F.lit(0.975)), 1).alias("high_pct"),
        )
        .filter("hours is not null")
        .orderBy("weather", "month")
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--first-month", required=True, help="for example 2025-11-01")
    parser.add_argument("--last-month", required=True, help="for example 2026-10-01")
    parser.add_argument("--demand-path", required=True, help="folder for the Parquet files")
    parser.add_argument("--effect-table", required=True)
    args = parser.parse_args()

    spark = SparkSession.builder.getOrCreate()
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    period = F.col("source_month").between(args.first_month, args.last_month)

    demand = hourly_zone_demand(spark.table(f"{SILVER}.trips").filter(period))
    (
        demand.withColumn("year", F.year("source_month"))
        .withColumn("month", F.date_format("source_month", "MM"))
        .drop("source_month")
        .repartition("year", "month")  # one file per month instead of many small ones
        .write.mode("overwrite")
        .partitionBy("year", "month")
        .parquet(args.demand_path)
    )
    demand = spark.read.parquet(args.demand_path)  # read back, so the trips are counted only once
    hours = city_hours(demand, spark.table(f"{SILVER}.weather_hourly").filter(period))
    effects(hours).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(args.effect_table)
    spark.table(args.effect_table).orderBy("weather", "month").show(50, truncate=False)


if __name__ == "__main__":
    main()
