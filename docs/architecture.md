# System architecture

## Collection and transformation

[The CLI](../main.py) and the installed `traffic-etl` command delegate to `src.cli:main`. The [Python package definition](../pyproject.toml) packages the collector and selected configuration resources. Analysis code runs separately from the repository checkout.

1. The collector uses a local OSM graph, versioned candidate paths, a capture plan and a request budget. A persistent ledger records attempts across restarts.
2. TomTom Orbis v2 Vector Flow Tiles provide OpenLR references and traffic measurements. Offline processing matches directed geometry and partitions covered lengths into non-overlapping intervals.
3. The pipeline joins weather and static attributes, records quality reasons and publishes intermediate tables under `data/interim/publication/`. Its manifest identifies partitions and checksums.
4. The research pipeline integrates approved captures into a frozen source snapshot. Separate scope and quality steps produce research inputs. See [methods](methodology.md).

The [Actions definition](../.github/workflows/capture_13paths.yml) uses schedule and manual dispatch. A documentation push does not request a live capture. The [Worker](../cloudflare_worker/README.md) has its own JavaScript runtime. Read the [collector safety boundary](collector.md#safety-boundary) before any operational work. Do not deploy or dispatch from an analysis task.

## Research boundaries

| Layer | Contract |
|---|---|
| Acquisition | 13 source directions. Original captures and ledger remain private. |
| Research | 12 directions, one immutable calendar and split, with source provenance retained. |
| Modeling | Training-only design, validation selection, frozen test evaluation. |
| Full-period statistics | Separate post-evaluation namespace. No path back to feature or model selection. |
| Reporting | Only approved aggregates and minimized session fields leave the internal research pipeline. |

## Dashboard integration

[Export code](../analysis/phase5c/export.py) produces observed replay sessions, historical references, a route catalog and fixed result panels. A session contains 37 frames. Each frame uses 12 distinct direction IDs. The composite key is local date, time slot and direction ID. Unknown measurement and publication times remain null. A schedule timestamp is never evidence of freshness.

| View | Data boundary |
|---|---|
| Research | Only the frozen 24 dates. Use a reference that excludes the displayed date. |
| Operational | Only separately validated sessions. Compare to the fixed research reference. |
| All available data | Deduplicate by key, preserve source labels and count the actual days loaded. |

Reference rows use direction, time slot and day type. Each metric has its own valid count, mean, median and quartiles. Leave percentage differences undefined for a missing or zero baseline. These summaries serve descriptive replay only. The model's historical features stay frozen.

The [replay builder](../dynamic/tao_demo.py) loads research and operational packages through separate contracts. The [local adapter](operational_sync.md) verifies the encrypted artifact and builds a new generation before switching CURRENT. A failed check leaves the prior generation available. The last verified replay covered 24 research days and six additional dates (14, 15 and 21–24 December). Synthetic demonstrations stay separate.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/system-dark.png">
  <img src="assets/system-light.png" width="840" alt="From traffic and weather APIs to a time-ordered benchmark, followed by full-period analysis and isolated replay.">
</picture>
