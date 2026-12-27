# Documentation

Start with the [project overview](../README.md). The English guides below describe the completed research workflow. The academic-defense-v1.0 tag retains the original project records.

| Question | Guide |
|---|---|
| How do collection, analysis and replay interact? | [System architecture](architecture.md) |
| How were the sample, metrics and forecasts defined? | [Research methods](methodology.md) |
| What is needed to reproduce a result? | [Installation and reproducibility](reproducibility.md) |
| How does a maintainer configure a collector? | [Collector operations](collector.md) and [Worker setup](../cloudflare_worker/README.md) |
| How do I update private replay after capture? | [Operational sync](operational_sync.md) |
| What does each field mean? | [Analytical dictionary](data_dictionary.md), [source dictionary](../analysis/phase1/dictionary.tsv) and [quality rules](../analysis/phase2a/quality.py) |

| Which results held up under sensitivity checks? | [Results and benchmarks](results.md) |
| Where does each transformation live? | [Analysis source index](../analysis/) |
| How do the interfaces differ? | [Static reports](../dashboard/) and [interactive replay](../dynamic/) |
