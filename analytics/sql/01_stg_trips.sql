-- Stage 01: Unified Raw -> Silver Cleaning Funnel & Audit for HVFHV + Yellow Taxi
-- Mirrors the sequential predicate audit defined in Chapter 2 (scripts/chapter_02/02_preprocess_and_audit.py),
-- while explicitly preserving NULL vs 0.0 distinction on cbd_congestion_fee.

CREATE OR REPLACE VIEW _raw_unified AS
SELECT
    'hvfhv' AS mode,
    CAST(pickup_datetime AS TIMESTAMP) AS pickup_datetime,
    CAST(dropoff_datetime AS TIMESTAMP) AS dropoff_datetime,
    CAST(PULocationID AS INTEGER) AS PULocationID,
    CAST(DOLocationID AS INTEGER) AS DOLocationID,
    CAST(trip_miles AS DOUBLE) AS trip_miles,
    CAST(trip_time AS DOUBLE) AS trip_time,
    CAST(base_passenger_fare AS DOUBLE) AS fare_amount,
    CAST(cbd_congestion_fee AS DOUBLE) AS cbd_congestion_fee
FROM src_raw_hvfhv
UNION ALL
SELECT
    'yellow' AS mode,
    CAST(tpep_pickup_datetime AS TIMESTAMP) AS pickup_datetime,
    CAST(tpep_dropoff_datetime AS TIMESTAMP) AS dropoff_datetime,
    CAST(PULocationID AS INTEGER) AS PULocationID,
    CAST(DOLocationID AS INTEGER) AS DOLocationID,
    CAST(trip_distance AS DOUBLE) AS trip_miles,
    CAST(EPOCH(tpep_dropoff_datetime - tpep_pickup_datetime) AS DOUBLE) AS trip_time,
    CAST(fare_amount AS DOUBLE) AS fare_amount,
    CAST(cbd_congestion_fee AS DOUBLE) AS cbd_congestion_fee
FROM src_raw_yellow;

CREATE OR REPLACE VIEW _predicates AS
SELECT
    mode,
    -- Partition funnel audit by pickup_datetime month to match NYC TLC raw file boundaries
    -- (avoids shifting Jan 31 23:xx -> Feb 01 00:xx midnight-crossing trips into Feb funnel).
    strftime(COALESCE(pickup_datetime, dropoff_datetime), '%Y-%m') AS year_month,
    pickup_datetime,
    dropoff_datetime,
    PULocationID,
    DOLocationID,
    trip_miles,
    trip_time,
    fare_amount,
    cbd_congestion_fee,
    (
        pickup_datetime IS NOT NULL
        AND dropoff_datetime IS NOT NULL
        AND PULocationID IS NOT NULL
        AND DOLocationID IS NOT NULL
        AND trip_miles IS NOT NULL
        AND trip_time IS NOT NULL
        AND fare_amount IS NOT NULL
    ) AS c1_non_null,
    (
        PULocationID BETWEEN 1 AND 263
        AND DOLocationID BETWEEN 1 AND 263
    ) AS c2_zones,
    (
        dropoff_datetime > pickup_datetime
        AND trip_time > 0
        AND trip_miles > 0.0
    ) AS c3_pos,
    (
        fare_amount > 0.0
        AND fare_amount <= 500.0
    ) AS c4_fare,
    (
        trip_time <= 14400.0
        AND trip_miles <= 100.0
        AND trip_time > 0
        AND (trip_miles / (trip_time / 3600.0)) <= 80.0
    ) AS c5_bounds
FROM _raw_unified;

CREATE OR REPLACE TABLE audit_cleaning_funnel AS
SELECT
    mode,
    year_month,
    COUNT(*) AS n0_raw_rows,
    COUNT(*) FILTER (WHERE c1_non_null) AS n1_non_null,
    COUNT(*) FILTER (WHERE c1_non_null AND c2_zones) AS n2_zones_1_263,
    COUNT(*) FILTER (WHERE c1_non_null AND c2_zones AND c3_pos) AS n3_positive_time_dist,
    COUNT(*) FILTER (WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare) AS n4_fare_bounds,
    COUNT(*) FILTER (WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare AND c5_bounds) AS n5_silver_clean,
    COUNT(*) FILTER (
        WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare AND c5_bounds
          AND cbd_congestion_fee IS NULL
    ) AS silver_cbd_null_rows,
    COUNT(*) FILTER (
        WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare AND c5_bounds
          AND cbd_congestion_fee = 0.0
    ) AS silver_cbd_zero_rows,
    COUNT(*) FILTER (
        WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare AND c5_bounds
          AND cbd_congestion_fee > 0.0
    ) AS silver_cbd_positive_rows
FROM _predicates
WHERE year_month BETWEEN '2026-01' AND '2026-09'
GROUP BY mode, year_month
ORDER BY mode, year_month;

CREATE OR REPLACE VIEW stg_trips_clean AS
SELECT
    mode,
    pickup_datetime,
    dropoff_datetime,
    PULocationID,
    DOLocationID,
    trip_miles,
    trip_time,
    fare_amount,
    cbd_congestion_fee
FROM _predicates
WHERE c1_non_null AND c2_zones AND c3_pos AND c4_fare AND c5_bounds;
