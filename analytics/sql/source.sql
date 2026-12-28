-- Check the published masks against their inputs. Invalid metrics may retain values.
-- ICT is UTC+07 throughout the study. Compare instants independently of the host time zone.
WITH source AS (
    SELECT *, coalesce(quality_reason_codes, '') AS codes FROM stg_traffic_observations
)
SELECT
    count(*) FILTER (WHERE NOT ends_with(s.scheduled_at, '+07:00')
        OR f.scheduled_at IS DISTINCT FROM
           ((f.local_date + f.time_slot - INTERVAL '7 hours') AT TIME ZONE 'UTC')
        OR s.day_of_week::INTEGER IS DISTINCT FROM isodow(f.local_date)
        OR s.day_type IS DISTINCT FROM IF(isodow(f.local_date) > 5, 'weekend', 'weekday')) AS calendar_errors,
    count(*) FILTER (WHERE s.segment_direction_id IS DISTINCT FROM
                    s.segment_id || '__' || s.direction_id OR s.road_name IS NULL) AS route_errors,
    count(*) FILTER (WHERE f.is_missed_slot IS DISTINCT FROM contains(codes, 'MISSING_CAPTURE')
                    OR f.is_partial_slot IS DISTINCT FROM contains(codes, 'PARTIAL_CAPTURE')) AS capture_errors,
    count(*) FILTER (WHERE f.ci IS DISTINCT FROM s.ci::DOUBLE
        OR f.current_speed_kmh IS DISTINCT FROM s.current_speed_kmh::DOUBLE
        OR f.precipitation_mm IS DISTINCT FROM s.precipitation_mm::DOUBLE
        OR f.weather_code IS DISTINCT FROM s.weather_code::DOUBLE) AS measurement_changes,
    count(*) FILTER (WHERE f.valid_ci IS DISTINCT FROM coalesce(
        f.ci BETWEEN 0 AND 1 AND f.ci = s.ci_raw::DOUBLE AND s.ci_ready::BOOLEAN
        AND s.ci_status = 'valid' AND NOT f.is_missed_slot
        AND s.target_valid_coverage::DOUBLE BETWEEN 0.95 - 1e-9 AND 1 + 1e-9
        AND NOT contains(codes, 'TARGET_COVERAGE_LOW'), false)) AS ci_mask_errors,
    count(*) FILTER (WHERE f.valid_speed IS DISTINCT FROM coalesce(
        f.current_speed_kmh >= 0 AND NOT f.is_missed_slot
        AND s.absolute_speed_coverage::DOUBLE BETWEEN 0.95 - 1e-9 AND 1 + 1e-9
        AND NOT contains(codes, 'ABSOLUTE_SPEED_COVERAGE_LOW'), false)) AS speed_mask_errors,
    count(*) FILTER (WHERE f.valid_weather IS DISTINCT FROM coalesce(
        f.precipitation_mm >= 0 AND f.weather_code IS NOT NULL AND NOT f.is_missed_slot
        AND s.weather_grid_distance_m::DOUBLE BETWEEN 0 AND 5000
        AND s.weather_gap_s::DOUBLE BETWEEN -60 AND 900
        AND epoch(f.scheduled_at - f.weather_valid_at) = s.weather_gap_s::DOUBLE
        AND s.precipitation_window_end::TIMESTAMPTZ = f.weather_valid_at
        AND s.precipitation_interval_seconds::DOUBLE > 0
        AND epoch(f.weather_valid_at - s.precipitation_window_start::TIMESTAMPTZ)
            = s.precipitation_interval_seconds::DOUBLE
        AND NOT regexp_matches(codes, 'WEATHER_MISSING|WEATHER_STALE|WEATHER_GRID_FAR'), false))
        AS weather_mask_errors
FROM source s JOIN fact_traffic_observation f USING (observation_id);
