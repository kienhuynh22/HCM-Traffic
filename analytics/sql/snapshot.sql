-- Snapshot-specific regressions for 20261213_main12_v1 only.
WITH daily AS (
    SELECT local_date, count(*) AS n, count(DISTINCT time_slot) AS slots
    FROM fact_traffic_observation GROUP BY local_date
)
SELECT (SELECT count(*) FROM dim_date) AS dates,
       (SELECT count(*) FROM dim_direction) AS directions,
       (SELECT count(DISTINCT road_name) FROM dim_direction) AS roads,
       (SELECT count(*) FROM dim_time) AS slots,
       (SELECT count(*) FROM daily WHERE n <> 444 OR slots <> 37) AS bad_days,
       (SELECT count(*) FROM dim_time WHERE minutes_from_start NOT BETWEEN 0 AND 180
        OR minutes_from_start % 5 <> 0 OR date_part('microseconds', time_slot) <> 0) AS bad_slots,
       count(*) FILTER (WHERE local_date NOT BETWEEN DATE '2026-11-19' AND DATE '2026-12-13'
                        OR local_date = DATE '2026-11-23') AS outside_research,
       count(*) FILTER (WHERE is_missed_slot) AS missed,
       count(*) FILTER (WHERE is_missed_slot AND local_date = DATE '2026-11-26'
                        AND time_slot = TIME '16:00') AS missed_opening,
       count(*) FILTER (WHERE is_domain_violation) AS domain_violations
FROM fact_traffic_observation;
