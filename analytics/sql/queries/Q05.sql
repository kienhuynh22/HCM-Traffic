-- How do weekends differ? One row per estimator, eligible CI only, weekday denominator.
WITH daily AS (
    SELECT local_date, day_type, avg(ci) AS day_ci, sum(ci) AS total_ci, count(*) AS n
    FROM fact_traffic_observation JOIN dim_date USING (local_date)
    WHERE valid_ci GROUP BY local_date, day_type
), estimates AS (
    SELECT 'pooled' AS method, day_type, sum(total_ci) / sum(n) AS mean_ci FROM daily GROUP BY day_type
    UNION ALL
    SELECT 'day_balanced', day_type, avg(day_ci) FROM daily GROUP BY day_type
), contrasts AS (
    SELECT method, max(mean_ci) FILTER (WHERE day_type = 'weekday') AS weekday,
           max(mean_ci) FILTER (WHERE day_type = 'weekend') AS weekend
    FROM estimates GROUP BY method
)
SELECT *, weekend - weekday AS gap, abs(weekend - weekday) AS absolute_gap,
       100.0 * (weekend - weekday) / nullif(weekday, 0) AS pct
FROM contrasts ORDER BY method;
