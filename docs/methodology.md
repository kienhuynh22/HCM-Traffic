# Research methods

## Study background

HCM-Traffic began as a DS111 team study. Huỳnh Chí Kiên led the project and coordinated data collection,
ETL, geospatial processing, exploratory and statistical analysis, the evaluation protocol, final scoring,
integration and dashboard synchronization. Nguyễn Gia Hiển designed the forecast task, engineered features,
implemented baselines and models, and ran comparative experiments. Nguyễn Hữu Bảo Lộc built the static and
dynamic dashboards and interactive visualizations, and prepared the report and presentation.

## Sample and measurement

The source snapshot `20261213_v1` contains 13 monitored directions. The [scope procedure](../analysis/scope.py) used minimum geometry distances and a minimum spanning tree to select a connected urban cluster. The review followed a completeness audit, so selection bias is possible. [The retained scope](../analysis/study_scope.json) excludes the peripheral Lê Quý Đôn direction. Use only `20261213_main12_v1` for the study.

The local calendar spans 19 November through 13 December 2026. No session was captured on 23 November. The missing first slot on 26 November remains in the grid. Twelve directions times 37 scheduled slots times 24 observed days yield 10,656 keys. A key can exist without a valid measurement.

[Target calculation](../src/processing/target.py) weights one minus relative speed by accepted interval length. Absolute speed uses a length-weighted harmonic mean over its own valid coverage. They share source information. Their correlation cannot serve as independent validation.

## Data quality

The [dictionary](../analysis/phase1/dictionary.tsv) covers 83 source columns. The analytical table preserves those fields and adds seven Boolean indicators from [Phase 2A](../analysis/phase2a/quality.py).

| Indicator | Use |
|---|---|
| `valid_ci` | Congestion index in the accepted domain, 10,221 valid values |
| `valid_speed` | Accepted current speed in km/h, 10,017 valid values |
| `valid_weather` | Valid weather code and precipitation, 10,604 valid values |
| `valid_all_metrics` | Intersection of the three flags, 9,940 keys |
| `is_missed_slot`, `is_partial_slot` | Collection status, distinct from metric availability |
| `is_domain_violation` | A domain rule failed. Investigate the relevant field. |

Use each metric's mask and intersect masks for paired analyses. Retain missing values and valid extremes. The full-period table uses no model imputation. Provenance is stored separately by observation ID.

## Forecast protocol

| Partition | Dates in 2026 | Days | Use |
|---|---|---:|---|
| Training | 19 Nov–3 Dec, excluding 23 Nov | 14 | Design and three expanding-window folds |
| Validation | 4–9 Dec | 6 | One-time candidate selection |
| Test | 10–13 Dec | 4 | One-time final evaluation |

At each five-minute origin from 16:00 through 18:45 ICT, predict CI 15 minutes later. Dynamic inputs stop at the simulated cutoff, five or ten minutes before the origin. The corresponding gaps from cutoff to target are 20 and 25 minutes. Static attributes and known calendar features have different availability rules.

Fit preprocessing, historical means and baseline coefficients only on the training portion of each fold. B1 uses the most recent eligible value with a historical fallback. B2 uses the historical mean. B3 estimates a constrained blend of the two and falls back to history when the recent value is missing.

The validation winner was a random forest with 200 trees, maximum depth 10, minimum leaf size 15, square-root feature sampling and seed 42. The final fit used 20 days and 7,850 valid labels. Final errors pool the 1,570 valid targets among 1,632 test keys. The reported MAE reduction is the baseline MAE minus the model MAE, divided by the baseline MAE. Coverage is measured against valid labels. No operational predictions were produced.

## Post-evaluation analysis

[Descriptive analysis](../analysis/phase5a/) and [statistical checks](../analysis/phase5b/) use `research_full24_v1` after the final evaluation. This sample overlaps training. Comparisons with preliminary estimates measure stability.

- Average valid measurements within each date, then weight dates equally. Subtract the weekday mean from the weekend mean. Resample entire days with replacement within the 16 weekday and eight weekend strata. Preserve repetitions in 10,000 draws with seed 42 and report the 2.5th and 97.5th percentiles.
- Compare rain above zero with zero precipitation in 15-minute windows. Adjacent readings can repeat a window. Never sum them. Recompute eligible direction–slot cells with both states in each draw. Only 2,639 of 10,000 CI draws kept all 444 cells. The matched difference was −0.00482 with a 95% interval of −0.02674 to +0.01141.
- Match opposite directions at the same date and time. Pair lags by exact timestamps within a direction and date. Do not compress gaps. Aggregate infrastructure to one record per direction.
- Compare available observations with complete sessions. Two directions supplied 65% of rows in the strict complete sample. Equal-day speed differences nearly disappeared under that filter.

These are observational comparisons. The statistical specification followed exploratory analysis. Individual bootstrap intervals do not correct for multiple comparisons or dependence between adjacent dates.
