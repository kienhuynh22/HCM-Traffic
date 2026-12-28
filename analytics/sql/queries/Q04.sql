-- Which [start, start + 15 min) has the highest CI? Equal weight per day-balanced slot.
-- Require all three non-null profile values at exact five-minute offsets.
WITH windows AS (
    SELECT a.time_slot AS start_slot, a.time_slot + INTERVAL '15 minutes' AS end_exclusive,
           (a.mean_ci + b.mean_ci + c.mean_ci) / 3 AS mean_ci
    FROM ci_profile a
    JOIN ci_profile b ON b.time_slot = a.time_slot + INTERVAL '5 minutes'
    JOIN ci_profile c ON c.time_slot = a.time_slot + INTERVAL '10 minutes'
)
SELECT *, 1.0 / count(*) OVER () AS peak_weight
FROM (SELECT * FROM windows WHERE mean_ci = (SELECT max(mean_ci) FROM windows)) winners
ORDER BY start_slot;
