-- When does CI peak? Per slot, average valid directions within date, then weight dates equally.
-- Share peak weight between exact ties.
WITH profile AS (
    SELECT *, mean_ci = max(mean_ci) OVER () AS is_peak FROM ci_profile
)
SELECT *, CASE WHEN is_peak THEN 1.0 / count(*) FILTER (WHERE is_peak) OVER ()
               ELSE 0 END AS peak_weight
FROM profile ORDER BY time_slot;
