-- How selective is a complete session? Require joint validity at every scheduled slot.
-- Per direction, report retained sessions, sample share and the two largest shares combined.
WITH sessions AS (
    SELECT local_date, segment_direction_id,
           count(*) FILTER (WHERE valid_all_metrics) = (SELECT count(*) FROM dim_time) AS complete
    FROM fact_traffic_observation GROUP BY local_date, segment_direction_id
), counts AS (
    SELECT segment_direction_id, count(*) AS sessions_n, count(*) FILTER (WHERE complete) AS kept
    FROM sessions GROUP BY segment_direction_id
), totals AS (
    SELECT *, sum(sessions_n) OVER () AS total_sessions, sum(kept) OVER () AS total_kept,
           row_number() OVER (ORDER BY kept DESC, segment_direction_id) AS position
    FROM counts
)
SELECT *, 100.0 * total_kept / total_sessions AS retained_pct,
       100.0 * kept / nullif(total_kept, 0) AS sample_pct,
       100.0 * sum(kept) FILTER (WHERE position <= 2) OVER () / nullif(total_kept, 0) AS top_two_pct
FROM totals ORDER BY position;
