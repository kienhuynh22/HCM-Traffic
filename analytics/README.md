# Offline traffic analytics

Eight [SQL queries](sql/queries/) reproduce selected descriptive analyses after the forecast benchmark was frozen.
DuckDB runs in the Python process. Build and validation need no credentials, network access or extension downloads.

## Public checks

From the repository root in PowerShell with Python 3.11 and Git:

```powershell
py -3.11 -m venv .local/sql-env
$py = ".local/sql-env/Scripts/python.exe"
& $py -m pip install -r requirements-analytics.txt
& $py scripts/check_public.py
& $py tests/test_sql_analytics.py -v
& $py analytics/traffic.py --help
```

Tests bind and execute the model, checks and queries on empty relations derived from the
[field schema](../analysis/phase1/dictionary.tsv). They also exercise missing inputs and schema drift.
These tests cannot verify research values.

## Authorized local use

Set `HCM_FULL24` to the private Phase 5A directory for `20261213_main12_v1`.
It must contain the original `RESEARCH_FULL24_MANIFEST.json`, `research_full24_v1/analytical.csv`
and the `tables/` CSV files for week, peak, window15, routes, profile, quality_direction,
quality_session and sessions. The CLI verifies SHA-256 against the manifest pinned in
[the Python study](../analysis/phase5b/core.py). A re-export or replay dataset will fail verification.

```powershell
& $py analytics/traffic.py build --input "$env:HCM_FULL24"
& $py analytics/traffic.py validate --input "$env:HCM_FULL24"
& $py analytics/traffic.py query Q05
```

Use `--db path/to/file.duckdb` consistently to override `.local/analytics/full24.duckdb`.
Reserve that file for this tool and close other connections before rebuilding.
Build validates a fresh database and replaces the previous file only after success.
Validate opens the stored database read-only and checks staging against the original CSV in both directions.
A required failure exits nonzero, reports the first failure and marks remaining checks NOT RUN.
Query prints local results. Treat the database, console output and any exports as private.

## Grain and keys

[Model SQL](sql/model.sql) projects the 90 CSV fields in `stg_traffic_observations` (text, blanks as NULL)
into typed views. Each fact represents one scheduled ICT date × five-minute slot × road direction.
The composite key is `(local_date, time_slot, segment_direction_id)`. The source observation ID is also unique.

```mermaid
erDiagram
    dim_date ||--o{ fact_traffic_observation : local_date
    dim_time ||--o{ fact_traffic_observation : time_slot
    dim_direction ||--o{ fact_traffic_observation : segment_direction_id
```

Dimensions carry ISO weekday and day type, minutes from session start, and road and direction metadata.
Keys are checked by validation queries. The fact keeps the scheduled instant, CI, current speed, weather
and all seven quality flags. Use local date and slot for ICT grouping. Timestamp display can vary by client.
Weather values can share a grid or repeat a precipitation window. Do not sum them across observations.

## Query guide

Run any file against the built database or pass its ID to `query`.

| ID | Question | Method |
|---|---|---|
| [Q01](sql/queries/Q01.sql) | How much is usable? | Each mask over all scheduled keys |
| [Q02](sql/queries/Q02.sql) | Where is coverage uneven? | Valid and missing or invalid counts by direction |
| [Q03](sql/queries/Q03.sql) | When does CI peak? | Mean of daily slot means in `ci_profile` |
| [Q04](sql/queries/Q04.sql) | Which 15 minutes are busiest? | Equal weight at start, +5 and +10 minutes, exclusive end |
| [Q05](sql/queries/Q05.sql) | How do weekends differ? | Equal observation vs equal date weights, weekend minus weekday relative to weekday |
| [Q06](sql/queries/Q06.sql) | Which directions rank highest each day? | `daily_ranking` uses valid CI and descending RANK with ties |
| [Q07](sql/queries/Q07.sql) | Which hotspots persist? | Days ranked 1–3 divided by all study dates |
| [Q08](sql/queries/Q08.sql) | Who remains after strict filtering? | All slots jointly valid per direction-day, retained shares by direction |

## Validation scope

[Contract](sql/contract.sql) and [source](sql/source.sql) checks cover keys, join cardinality,
ICT alignment, missing values and measurement eligibility under the [quality rules](../analysis/phase2a/quality.py).
They consume the approved flags and leave upstream registry and geospatial checks to the original pipeline.
[Snapshot checks](sql/snapshot.sql) apply only to Full24, including the missed opening and excluded date.
[Reconciliation](traffic.py) checks the Python profile, window, weekday contrasts, session means,
ranks, top-three frequencies and retention. Counts and times must match exactly.
Absolute tolerances allow floating-point summation differences of 1e-12 CI and 1e-10 percentage points
for relative contrasts. No bootstrap, model scoring or operational replay runs here.
