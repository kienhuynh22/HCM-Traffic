-- How complete is Full24? One row, all scheduled keys in each denominator.
WITH coverage AS (
    SELECT count(*) AS scheduled,
           count(*) FILTER (WHERE valid_ci) AS ci_n,
           count(*) FILTER (WHERE valid_speed) AS speed_n,
           count(*) FILTER (WHERE valid_weather) AS weather_n,
           count(*) FILTER (WHERE valid_all_metrics) AS joint_n
    FROM fact_traffic_observation
)
SELECT *, 100.0 * ci_n / nullif(scheduled, 0) AS ci_pct,
          100.0 * speed_n / nullif(scheduled, 0) AS speed_pct,
          100.0 * weather_n / nullif(scheduled, 0) AS weather_pct,
          100.0 * joint_n / nullif(scheduled, 0) AS joint_pct
FROM coverage;
