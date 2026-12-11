-- Stage 02: Star Schema Conformed Dimensions (Taxi Zones with EPSG:32618 CRZ groups, Time Period, Study Months)

CREATE OR REPLACE TABLE dim_taxi_zones AS
SELECT
    CAST(LocationID AS INTEGER) AS location_id,
    CAST(Borough AS VARCHAR) AS borough,
    CAST(Zone AS VARCHAR) AS zone_name,
    CAST(analytical_group AS VARCHAR) AS analytical_group,
    CAST(polygon_area_km2 AS DOUBLE) AS polygon_area_km2,
    CAST(area_valid AS BOOLEAN) AS area_valid
FROM src_zones_spatial;

CREATE OR REPLACE TABLE dim_time_period AS
SELECT * FROM (
    VALUES
        ('Daytime', '05:00-20:59 (CRZ Peak)', 16),
        ('Nighttime', '21:00-04:59 (CRZ Overnight)', 8)
) AS t(time_period, hour_window_label, hours_per_day);

CREATE OR REPLACE TABLE dim_months AS
SELECT
    year_month,
    CAST(date_part('day', LAST_DAY(STRPTIME(year_month || '-01', '%Y-%m-%d'))) AS INTEGER) AS days_in_month
FROM (
    SELECT DISTINCT strftime(dropoff_datetime, '%Y-%m') AS year_month
    FROM stg_trips_clean
    WHERE dropoff_datetime >= TIMESTAMP '2026-01-01 00:00:00'
      AND dropoff_datetime < TIMESTAMP '2026-10-01 00:00:00'
) sub
ORDER BY year_month;
