# HCM Traffic

**Urban Traffic Congestion Analysis and Short-Term Forecasting in Ho Chi Minh City**

## Project overview

When does congestion peak, how does it differ between weekdays and weekends, and how well can we forecast it 15 minutes ahead?
This DS111 project combines TomTom traffic observations, OpenStreetMap road attributes and Open-Meteo weather data.
We studied 12 directions across eight roads over 24 afternoons.

Weekend congestion averaged **9.96% lower** in this sample.
A random forest reduced mean absolute error by **3.89%** against a hybrid baseline on four held-out days.

[Study methods](docs/methodology.md) · [Dashboard access](#interactive-dashboard) · [Documentation](docs/README.md)

| Project highlights | Scope |
|---|---|
| Collection | 37 five-minute slots per afternoon, 16:00–19:00 ICT |
| Research sample | 10,656 scheduled direction–time keys |
| Statistical analysis | Day-balanced contrasts and a stratified day bootstrap |
| Forecasting | Expanding-window cross-validation and chronological evaluation |
| Delivery | Offline replay, historical comparisons and fixed research summaries |

## Key findings

- The average congestion profile peaked at 17:55. The highest three consecutive samples fell in the 17:45–18:00 window.
- Trương Định (d430 A→B) ranked among the three most congested directions on 23 of 24 days.
- The weekend difference in the congestion index (CI) was −0.03675. Its 95% bootstrap interval was −0.05827 to −0.01461.
- Requiring complete sessions retained just 60 of 288 direction-days and substantially changed the speed estimates.
- The rainfall association remained uncertain after balancing direction and time of day.

## Dataset

The research period covers 19 November through 13 December 2026, excluding 23 November, when no session was recorded.
The collector monitored 13 directions. A geographic scope review retained 12 for the study.
The [scope figure](reports/phase1b/study_scope.png) shows the selection.

Each key identifies a direction, date and scheduled time. Of 10,656 keys, 10,221 have valid CI and 10,017 have valid speed.
We retained missing measurements and applied a separate quality mask to each metric.
See the [source dictionary](analysis/phase1/dictionary.tsv) and [scope definition](analysis/study_scope.json).

## System architecture

```mermaid
flowchart TD
    A["Data collection"] --> B["Data validation and scope selection"]
    B --> C["Temporal split"]
    C --> D["Train-only analysis and modeling"]
    D --> E["Validation and model selection"]
    E --> F["Refit and final evaluation"]
    F --> G["Post-evaluation full-period analysis"]
    G --> H["Dashboard and reporting"]
    F --> H
    I["Separate operational sessions"] --> J["Operational quality checks"]
    J --> K["Dashboard replay only"]
```

We froze the model and completed the final evaluation before analyzing the full research period.
Additional operational sessions enter a separate dashboard view and never change the research sample or model scores.

## Interactive dashboard

The [static dashboard](https://github.com/Banhloc/HCM-Traffic/tree/ee6510a2757abd4f7f726740c096fd749ed460ef/dashboard)
and [dynamic replay prototype](https://github.com/Banhloc/HCM-Traffic/tree/823f440c745ede29dd62f6ae7c7bda3b002a78a4/dynamic)
are maintained separately pending integration. The linked revisions include source and setup notes in Vietnamese.

The research export passed the Python session validator. End-to-end interface acceptance is pending.
Observed replay uses historical data. Synthetic demonstrations and observed sessions carry separate labels.
See the [integration guide](docs/architecture.md#dashboard-integration) for access requirements and limitations.

## Machine learning

The target is CI at time *t* + 15 minutes. Training used 14 days, validation used six and testing used four.
We used expanding-window cross-validation on training days and selected `RF_selected` on validation.
We then refit the selected configuration on 20 days and evaluated it once on 1,570 valid test targets.

| Fixed-latency simulation | Test MAE | Test RMSE | MAE reduction vs. B3 |
|---|---:|---:|---:|
| Primary · 5 minutes | 0.057788 | 0.076420 | 3.89% |
| Sensitivity · 10 minutes | 0.059645 | 0.078622 | 2.87% |

Errors are in CI units. B3 blends the latest available observation with a historical mean.
The [modeling source](https://github.com/HienGuit/HCM-Traffic/tree/88231b19c39300c3450854a1ed3be99dd7e1e11e/modeling)
is pinned to the reviewed revision. The simulation does not establish real-time deployment performance.

## Repository structure

| Location | Responsibility |
|---|---|
| [src/](src/) and [main.py](main.py) | Collection, map matching and transformation |
| [config/](config/) and [scripts/](scripts/) | Policies, example settings and operational helpers |
| [Worker](cloudflare_worker/) and [Actions](.github/workflows/) | Scheduling and capture controls |
| [analysis/](analysis/) | Integration, quality checks, statistical analysis, evaluation controls and export |
| [tests/](tests/) | Collector and infrastructure checks |
| [reports/phase1b/](reports/phase1b/) | Geographic scope evidence |
| [docs/](docs/) | Guides, research methods and project records |

## Quick start

A public checkout supports source inspection without API access.
From the repository root, list the study definitions and entry points with Git.

```powershell
git ls-files analysis/study_scope.json analysis/phase1/dictionary.tsv analysis/phase5a analysis/phase5b analysis/phase5c
```

For a local CLI check, follow the [Windows setup guide](docs/reproducibility.md) using 64-bit Python 3.11.
Once the collector environment is installed, the following command displays help without starting capture.

```powershell
.\.venv\Scripts\python.exe -B main.py --help
```

The public repository excludes raw responses, research snapshots, fitted models and private dashboard packages.
Reproducing the reported numbers requires authorized access to the frozen inputs.

## Documentation

- [Documentation index](docs/README.md) and [system architecture](docs/architecture.md)
- [Dataset, statistics and forecast protocol](docs/methodology.md)
- [Installation and reproducibility](docs/reproducibility.md) and [collector operations](docs/collector.md)

## Limitations

The sample covers four weekends, selected road directions and a three-hour daily window.
Repeated measurements share spatial and temporal structure. Missingness can change the composition of a comparison.
The findings describe this sample and cannot establish causal effects or represent all roads in Ho Chi Minh City.

## Contributors

| Contributor | Focus |
|---|---|
| Huỳnh Chí Kiên | Data engineering, research pipeline, statistics, evaluation controls and data export |
| Nguyễn Gia Hiển | Forecast design, feature engineering, model experiments and evaluation |
| Nguyễn Hữu Bảo Lộc | Dashboard, report and presentation |

## Data sources and attribution

[TomTom](https://developer.tomtom.com/) supplied traffic flow information.
Road data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Weather observations are from [Open-Meteo](https://open-meteo.com/).
See [NOTICE](NOTICE) for the inherited mapping attribution. Access to source code does not grant redistribution rights to the datasets.
