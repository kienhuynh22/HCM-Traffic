-- Which directions repeatedly rank in the top three? Include ties, divide by all study dates.
WITH frequency AS (
    SELECT segment_direction_id, count(*) FILTER (WHERE ci_rank <= 3) AS top_days,
           (SELECT count(*) FROM dim_date) AS study_days
    FROM dim_direction LEFT JOIN daily_ranking USING (segment_direction_id)
    GROUP BY segment_direction_id
)
SELECT *, 100.0 * top_days / study_days AS top_pct
FROM frequency ORDER BY top_days DESC, segment_direction_id;
