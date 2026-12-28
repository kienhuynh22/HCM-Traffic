-- Which directions rank highest each day? Daily means over valid CI, competition ranks.
SELECT * FROM daily_ranking ORDER BY local_date, ci_rank, segment_direction_id;
