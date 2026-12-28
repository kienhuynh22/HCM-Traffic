# HCM Traffic · Evening congestion in Ho Chi Minh City

We tracked eight roads over 24 afternoons to find when congestion peaked and how well we could forecast it 15 minutes ahead.

**17:55** was the peak of the average congestion profile. Weekends averaged **9.96% less congestion** than weekdays.
On four unseen dates, a random forest reduced mean absolute error by **3.89%** compared with a hybrid baseline.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/replay-dark.png">
  <img src="docs/assets/replay-light.png" width="840" alt="Dashboard illustration with a replay timeline and test errors for four forecasting methods.">
</picture>

*Illustration of the [offline dashboard](dynamic/) using published benchmark results. Replay controls do not change the scores.*

Project lead **Huỳnh Chí Kiên** built the collection and analysis pipelines, led the statistical work
and integrated evaluation controls and dashboard synchronization. [Meet the team](#contributors).

[Results](docs/results.md) · [Architecture](docs/architecture.md) · [Methods](docs/methodology.md) · [Field dictionary](docs/data_dictionary.md) · [Quick start](#quick-start)

## Evening congestion patterns

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/profile-dark.png">
  <img src="docs/assets/profile-light.png" width="840" alt="Pooled CI rose from 0.32144 to 0.38030 and eased to 0.36693. The day-balanced weekend difference was −0.03675 CI.">
</picture>

The busiest 15-minute window ran from 17:45 to just before 18:00 ICT. Only 43.85% of bootstrap draws
placed the peak at exactly 17:55. The window is a better guide than a single minute.

The left panel pools valid measurements. The right gives each date equal weight and shows the
absolute difference in congestion index (CI) with a 95% interval from 10,000 stratified day bootstrap draws.
Higher CI means slower traffic relative to reference speed.

- **Location mattered.** The Trương Định direction labeled d430 A→B ranked in the top three for congestion on 23 of 24 days.
- **Filtering changed the sample.** Only 60 of 288 direction-days had complete sessions. Two directions accounted for 65% of those.
- **The rain contrast narrowed** after balancing direction and time. These observations cannot establish causality.

## System architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/system-dark.png">
  <img src="docs/assets/system-light.png" width="840" alt="From traffic and weather APIs to a time-ordered benchmark, followed by full-period analysis and isolated replay.">
</picture>

Automated collection is disabled. The [static report](dashboard/) covers the study period.
The [sync adapter](operational_sync/) verified six additional dates for historical replay only.
The interactive view covers 30 days without changing the research sample or running live predictions.

## From measurements to a study sample

| Dimension | Coverage |
|---|---|
| Study period | 19 November–13 December 2026, with no session on 23 November |
| Schedule | 16:00–19:00 ICT, every five minutes, 37 slots per day |
| Geography | 13 monitored directions, 12 retained across eight roads |
| Grid | 10,656 scheduled observations, 83 source fields and seven quality flags |
| Eligible measurements | 10,221 congestion index (CI) values and 10,017 speed values |

The [geographic selection](analysis/scope.py) used a minimum spanning tree over road geometries.
We kept scheduled keys when readings were missing, including the missed opening slot on 26 November.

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
