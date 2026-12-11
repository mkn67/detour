-- Stage 03: Fact Table (Zone x Month x Period x Mode) and Normalized CRZ Monthly KPI Mart

CREATE OR REPLACE TABLE fct_zone_month_period_trips AS
SELECT
    strftime(dropoff_datetime, '%Y-%m') AS year_month,
    mode,
    DOLocationID AS location_id,
    CASE
        WHEN date_part('hour', dropoff_datetime) BETWEEN 5 AND 20 THEN 'Daytime'
        ELSE 'Nighttime'
    END AS time_period,
    COUNT(*) AS dropoff_trips,
    SUM(trip_miles) AS total_miles,
    SUM(trip_time) AS total_trip_time_sec,
    SUM(fare_amount) AS total_fare_usd,
    SUM(CASE WHEN cbd_congestion_fee > 0.0 THEN 1 ELSE 0 END) AS cbd_fee_positive_trips,
    SUM(CASE WHEN cbd_congestion_fee IS NOT NULL THEN 1 ELSE 0 END) AS cbd_fee_nonnull_trips,
    SUM(trip_miles) / NULLIF(SUM(trip_time) / 3600.0, 0) AS avg_speed_mph,
    AVG(fare_amount) AS avg_fare_usd
FROM stg_trips_clean
WHERE dropoff_datetime >= TIMESTAMP '2026-01-01 00:00:00'
  AND dropoff_datetime < TIMESTAMP '2026-10-01 00:00:00'
GROUP BY 1, 2, 3, 4;

CREATE OR REPLACE TABLE mart_crz_monthly_kpis AS
WITH area_by_group AS (
    SELECT
        analytical_group,
        COUNT(*) FILTER (WHERE area_valid) AS valid_zone_count,
        SUM(polygon_area_km2) FILTER (WHERE area_valid) AS total_valid_area_km2
    FROM dim_taxi_zones
    GROUP BY analytical_group
)
SELECT
    f.year_month,
    m.days_in_month,
    f.mode,
    z.analytical_group,
    f.time_period,
    tp.hours_per_day,
    SUM(f.dropoff_trips) AS dropoff_trips,
    a.valid_zone_count,
    a.total_valid_area_km2,
    CAST(SUM(f.dropoff_trips) AS DOUBLE) / NULLIF(a.total_valid_area_km2 * m.days_in_month * tp.hours_per_day, 0) AS trips_per_km2_per_hour,
    SUM(f.total_miles) / NULLIF(SUM(f.total_trip_time_sec) / 3600.0, 0) AS weighted_avg_speed_mph,
    SUM(f.total_fare_usd) / NULLIF(SUM(f.dropoff_trips), 0) AS weighted_avg_fare_usd,
    100.0 * SUM(f.cbd_fee_positive_trips) / NULLIF(SUM(f.cbd_fee_nonnull_trips), 0) AS cbd_fee_positive_share_pct
FROM fct_zone_month_period_trips f
JOIN dim_taxi_zones z ON f.location_id = z.location_id
JOIN dim_months m ON f.year_month = m.year_month
JOIN dim_time_period tp ON f.time_period = tp.time_period
JOIN area_by_group a ON z.analytical_group = a.analytical_group
GROUP BY
    f.year_month,
    m.days_in_month,
    f.mode,
    z.analytical_group,
    f.time_period,
    tp.hours_per_day,
    a.valid_zone_count,
    a.total_valid_area_km2
ORDER BY f.year_month, f.mode, z.analytical_group, f.time_period;
