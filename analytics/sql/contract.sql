-- Each column counts exceptions. Check dimension keys independently of fact cardinality.
WITH f AS (SELECT * FROM fact_traffic_observation),
joined AS (
    SELECT f.* FROM f JOIN dim_date USING (local_date)
    JOIN dim_time USING (time_slot) JOIN dim_direction USING (segment_direction_id)
)
SELECT
    count(*) FILTER (WHERE local_date IS NULL OR time_slot IS NULL
                     OR segment_direction_id IS NULL OR observation_id IS NULL) AS null_keys,
    count(*) - count(DISTINCT (local_date, time_slot, segment_direction_id)) AS duplicate_keys,
    count(*) - count(DISTINCT observation_id) AS duplicate_ids,
    (SELECT count(*) - count(DISTINCT local_date) FROM dim_date) AS date_key_errors,
    (SELECT count(*) - count(DISTINCT time_slot) FROM dim_time) AS time_key_errors,
    (SELECT count(*) - count(DISTINCT segment_direction_id) FROM dim_direction) AS direction_key_errors,
    (SELECT count(*) FROM stg_traffic_observations) - count(*) AS lost_rows,
    (SELECT count(*) FROM joined) - count(*) AS join_delta,
    (SELECT count(*) FROM f ANTI JOIN joined USING (observation_id)) AS orphan_keys,
    (SELECT count(*) FROM dim_date CROSS JOIN dim_time CROSS JOIN dim_direction) - count(*) AS grid_delta,
    count(*) FILTER (WHERE valid_ci IS NULL OR valid_speed IS NULL OR valid_weather IS NULL
                     OR valid_all_metrics IS NULL OR is_missed_slot IS NULL OR is_partial_slot IS NULL
                     OR is_domain_violation IS NULL) AS null_flags,
    count(*) FILTER (WHERE valid_all_metrics IS DISTINCT FROM
                     (valid_ci AND valid_speed AND valid_weather)) AS joint_errors,
    count(*) FILTER (WHERE is_missed_slot AND (is_partial_slot OR ci IS NOT NULL
                    OR current_speed_kmh IS NOT NULL OR weather_code IS NOT NULL
                    OR precipitation_mm IS NOT NULL)) AS missed_values,
    count(*) FILTER (WHERE valid_ci AND (ci IS NULL OR ci NOT BETWEEN 0 AND 1)) AS ci_domain,
    count(*) FILTER (WHERE valid_speed AND (current_speed_kmh IS NULL OR current_speed_kmh < 0
                    OR NOT isfinite(current_speed_kmh))) AS speed_domain,
    count(*) FILTER (WHERE valid_weather AND (precipitation_mm IS NULL OR precipitation_mm < 0
                    OR NOT isfinite(precipitation_mm) OR weather_code IS NULL
                    OR weather_code NOT IN (0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,
                                            71,73,75,77,80,81,82,85,86,95,96,97,99))) AS weather_domain
FROM f;
