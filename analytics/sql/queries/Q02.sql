-- Which directions lose measurements? Count each mask and its complement per direction.
SELECT segment_direction_id, count(*) AS scheduled,
       count(*) FILTER (WHERE valid_ci) AS ci_n,
       count(*) FILTER (WHERE NOT valid_ci) AS ci_missing_or_invalid,
       count(*) FILTER (WHERE valid_speed) AS speed_n,
       count(*) FILTER (WHERE NOT valid_speed) AS speed_missing_or_invalid,
       count(*) FILTER (WHERE valid_weather) AS weather_n,
       count(*) FILTER (WHERE NOT valid_weather) AS weather_missing_or_invalid,
       count(*) FILTER (WHERE valid_all_metrics) AS joint_n,
       count(*) FILTER (WHERE NOT valid_all_metrics) AS joint_missing_or_invalid,
       100.0 * count(*) FILTER (WHERE valid_all_metrics) / count(*) AS joint_pct
FROM fact_traffic_observation GROUP BY segment_direction_id ORDER BY segment_direction_id;
