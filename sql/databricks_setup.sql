-- Everything the project needs in Databricks. Safe to rerun: python src/setup_databricks.py
CREATE CATALOG IF NOT EXISTS taxi_weather COMMENT 'NYC taxi trips and weather';
CREATE SCHEMA IF NOT EXISTS taxi_weather.raw COMMENT 'Exactly what the sources sent';
CREATE VOLUME IF NOT EXISTS taxi_weather.raw.files COMMENT 'Raw files, one folder per month';
