# HCM Traffic | Urban congestion analytics and forecasting

When should a commuter expect the slowest stretch of the afternoon in Ho Chi Minh City?
We studied eight roads over 24 afternoons and tested how well a model could predict congestion 15 minutes ahead.

**17:55** was the peak of the average profile. Weekend congestion averaged **9.96% lower** than on weekdays.
A random forest cut mean absolute error by **3.89%** against a hybrid baseline on four held-out days.

**Status** · Research complete. Automated collection is paused. Historical replay runs locally with authorized data.
There is no live inference service.

[Findings](docs/results.md) · [Architecture](docs/architecture.md) · [Methods](docs/methodology.md) · [Field dictionary](docs/data_dictionary.md) · [Reproduction guide](docs/reproducibility.md)

## What the team built

- A budgeted collector that matches TomTom traffic observations to directed road geometry and joins weather data.
- A quality pipeline that makes missing readings visible and keeps measurement eligibility separate by metric.
- A chronological forecasting benchmark, with a recorded selection decision and a single final test.
- Two offline interfaces for exploring the study and replaying observed traffic.

As project lead, **Huỳnh Chí Kiên** built the collection infrastructure and analytical pipeline,
led the statistical analysis and integrated the evaluation controls and dashboard synchronization.
[Team responsibilities](#contributors) distinguish these contributions from model and dashboard development.

## System architecture

![Collection, chronological evaluation, full-period analysis and separate replay](docs/assets/system_architecture.svg)

GitHub Actions ran the collector with a Cloudflare Worker as an additional scheduling guard.
A persistent ledger tracked provider attempts and checkpoints supported recovery.
The historical capture window has closed. Reuse requires deliberate reconfiguration.

## From measurements to a study sample

| Dimension | Coverage |
|---|---|
| Study period | 19 November–13 December 2026, with no session on 23 November |
| Schedule | 16:00–19:00 ICT, every five minutes, 37 slots per day |
| Geography | 13 monitored directions, 12 retained across eight roads |
| Grid | 10,656 scheduled observations, 83 source fields and seven quality flags |
| Eligible measurements | 10,221 congestion index (CI) values and 10,017 speed values |

Higher CI means slower traffic relative to reference speed.
The [geographic selection](analysis/scope.py) used a minimum spanning tree over road geometries.
We kept scheduled keys when readings were missing, including the missed opening slot on 26 November.

## What the profiles show

![Mean congestion by time of day across the study](docs/assets/profile.svg)

- The highest three-sample window began at 17:45 and ended just before 18:00.
- Trương Định (d430 A→B) ranked among the three most congested directions on 23 of 24 days.
- Giving each date equal weight yielded a weekend difference of −0.03675 CI.
  The 95% interval from 10,000 stratified day bootstrap draws was −0.05827 to −0.01461.
- The rain contrast shrank after balancing direction and time. The data cannot establish a causal effect.
- Requiring complete sessions retained only 60 of 288 direction-days. Two directions supplied 65% of that sample.

## Forecasting benchmark

The team used 14 training days, six validation days and four test days in order.
We completed model selection and final scoring before exploring the full 24 days.
Of 9,420 valid forecasting targets across the study, 1,570 belonged to the test period.

| Held-out forecast | MAE | RMSE |
|---|---:|---:|
| Historical mean | 0.064511 | 0.085211 |
| Hybrid baseline (B3) | 0.060125 | 0.079357 |
| Random forest | **0.057788** | **0.076420** |

The model used 32 features before encoding and covered every valid test label.
Moving the information cutoff from five to ten minutes before the forecast origin raised MAE to 0.059645.
[Benchmark details](docs/results.md) explain coverage, fallback and error units.

## Dashboard preview

![Replay controls and data boundaries, schematic without observation data](docs/assets/replay.svg)

This schematic shows the controls without embedding private measurements.
The [static report](dashboard/) covers the research sample.
[Interactive replay](dynamic/) can add six separate operational dates for 30 available days.
The [local sync adapter](operational_sync/) verifies each session before switching builds.
Operational dates never enter the research statistics or forecast evaluation.

## Source guide

| Start here | What to inspect |
|---|---|
| [Collector](src/) · [Worker](cloudflare_worker/) · [Scripts](scripts/) | Matching, budgets and scheduling |
| [Analysis map](analysis/) | Integration, quality flags, exploration and statistical checks |
| [Modeling](modeling/) · [Evaluation](analysis/final_evaluation/) | Features, baselines and frozen evaluation |
| [Documentation](docs/) | Configuration, contracts and limitations |

## Quick start

With Python 3.11 and Git, run the public source checks from the repository root.

    python scripts/check_public.py

For isolated Windows environments and the private inputs needed to reproduce a build, see the [setup guide](docs/reproducibility.md).
Raw observations, credentials, fitted models and dashboards containing measurements stay outside Git.

## Limitations

These findings describe selected directions during one short afternoon study.
Consecutive days may be dependent. Four test dates provide limited evidence about performance in other seasons or districts.

## Contributors

This project began as a DS111 team study.

| Contributor | Responsibilities |
|---|---|
| Huỳnh Chí Kiên | Project leadership, orchestration, ETL, spatial scope, exploratory and statistical analysis, evaluation protocol, final scoring, sync and integration |
| Nguyễn Gia Hiển | Forecast design, feature engineering, baseline and model implementation, experiments and comparison |
| Nguyễn Hữu Bảo Lộc | Static and dynamic dashboards, interactive visualization, report and presentation |

## Data sources and attribution


[TomTom](https://developer.tomtom.com/) supplied traffic flow information.
Road data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Weather observations are from [Open-Meteo](https://open-meteo.com/).
See [NOTICE](NOTICE) for the inherited mapping attribution. Access to source code does not grant redistribution rights to the datasets.
