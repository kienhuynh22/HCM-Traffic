# Documentation

Start with the [project overview](../README.md). The English guides below describe the completed research workflow. Earlier phase documents record decisions at the time they were made.

| Question | Guide |
|---|---|
| How do collection, analysis and replay interact? | [System architecture](architecture.md) |
| How were the sample, metrics and forecasts defined? | [Research methods](methodology.md) |
| What is needed to reproduce a result? | [Installation and reproducibility](reproducibility.md) |
| How does a maintainer configure a collector? | [Collector operations](collector.md) and [Worker setup](../cloudflare_worker/README.md) |
| How do I update private replay after capture? | [Operational sync](operational_sync.md) |
| What does each field mean? | [Analytical dictionary](data_dictionary.md), [source dictionary](../analysis/phase1/dictionary.tsv) and [quality rules](../analysis/phase2a/quality.py) |

## Research records

The following materials include Vietnamese text. Read historical instructions in their original phase context. Prior restrictions on model development remain in effect even though descriptive reporting now covers the full study.

- [Original responsibilities](PHAN_CONG_CONG_VIEC_DS111.md) and [pipeline decisions](PIPELINE_DS111.md)
- [Scope figure](../reports/phase1b/study_scope.pdf), [data preparation](phases/PHASE_2A.md) and [training exploration](phases/PHASE_2B.md)
- [Forecast protocol](phases/PHASE_3B_1.md), [model reporting](phases/PHASE_4A_HIEN.md) and [full-period research](phases/PHASE_5.md)
- [Dashboard design](phases/DYNAMIC_DASHBOARD.md) and [phase records](phases/)

## Publication checklist

After interface acceptance, add one approved screenshot below the dashboard introduction in the root README. Use a repository-relative image and descriptive English alt text. Confirm its data rights, source label, visible time window and version. Remove personal paths and identifiers. Label a synthetic example explicitly. Never commit the HTML bundle or export a real session for the screenshot without permission.
