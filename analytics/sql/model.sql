-- One row per scheduled key, including missed captures. Staging retains all CSV fields.
CREATE VIEW dim_date AS
SELECT local_date::DATE AS local_date, day_of_week::INTEGER AS iso_weekday, day_type
FROM stg_traffic_observations GROUP BY ALL;

CREATE VIEW dim_time AS
SELECT time_slot::TIME AS time_slot,
       date_diff('minute', TIME '16:00', time_slot::TIME) AS minutes_from_start
FROM stg_traffic_observations GROUP BY ALL;

CREATE VIEW dim_direction AS
SELECT segment_direction_id, segment_id, direction_id, direction_label, road_name, road_type
FROM stg_traffic_observations GROUP BY ALL;

CREATE VIEW fact_traffic_observation AS
SELECT observation_id, local_date::DATE AS local_date, time_slot::TIME AS time_slot,
       segment_direction_id, scheduled_at::TIMESTAMPTZ AS scheduled_at,
       ci::DOUBLE AS ci, current_speed_kmh::DOUBLE AS current_speed_kmh,
       precipitation_mm::DOUBLE AS precipitation_mm, weather_code::INTEGER AS weather_code,
       weather_valid_at::TIMESTAMPTZ AS weather_valid_at,
       valid_ci::BOOLEAN AS valid_ci, valid_speed::BOOLEAN AS valid_speed,
       valid_weather::BOOLEAN AS valid_weather, valid_all_metrics::BOOLEAN AS valid_all_metrics,
       is_missed_slot::BOOLEAN AS is_missed_slot, is_partial_slot::BOOLEAN AS is_partial_slot,
       is_domain_violation::BOOLEAN AS is_domain_violation
FROM stg_traffic_observations;

-- Each observed date contributes once per clock slot. A missing date-slot stays NULL.
CREATE VIEW ci_profile AS
WITH daily AS (
    SELECT local_date, time_slot, avg(ci) FILTER (WHERE valid_ci) AS day_ci
    FROM fact_traffic_observation GROUP BY local_date, time_slot
)
SELECT time_slot, count(day_ci) AS contributing_days, avg(day_ci) AS mean_ci
FROM daily GROUP BY time_slot;

-- Python rank(method='min') gives tied directions the same rank and leaves gaps.
CREATE VIEW daily_ranking AS
WITH daily AS (
    SELECT local_date, segment_direction_id, count(*) AS valid_slots, avg(ci) AS mean_ci
    FROM fact_traffic_observation WHERE valid_ci GROUP BY local_date, segment_direction_id
)
SELECT *, rank() OVER (PARTITION BY local_date ORDER BY mean_ci DESC) AS ci_rank
FROM daily;
