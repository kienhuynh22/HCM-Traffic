# Installation and reproducibility

## Public checkout

Use a Windows PowerShell session at the repository root. The collector targets 64-bit Python 3.11. The exact pins in [requirements.txt](../requirements.txt) include Windows-specific packages. The [package metadata](../pyproject.toml) defines the collector's supported dependency ranges and console command.

For collector installation, review [setup.ps1](../scripts/setup.ps1) and follow [the setup procedure](collector.md#setup). Stop after step 1 for CLI help. Steps involving reference generation, credentials or capture are unnecessary for source inspection. Do not start a collection job to reproduce this study.

For analysis, use a separate Python 3.11 environment. The project records the following installation procedure for Windows. Package availability depends on the configured package index.

```powershell
python -m venv .venv-analysis
.\.venv-analysis\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv-analysis\Scripts\python.exe -B -m pip check
```

Check your Python version before creating the environment. Package consistency checks verify an installed environment. They do not verify installation on a fresh host.

| Component | Environment boundary |
|---|---|
| Collector | `.venv`, [collector pins](../requirements.txt) |
| Analysis | `.venv-analysis`, [analysis pins](../requirements-analysis.txt) |
| Worker | Separate JavaScript project with its own [package manifest](../cloudflare_worker/package.json) |
| Modeling | Dedicated environment following the [modeling instructions](../modeling/README.md) |
| Static and dynamic dashboards | Separate dashboard environment using the [dashboard dependency file](../dashboard/requirements.txt) |

## Module quick start

Run these PowerShell commands at the repository root using Python 3.11. They install separate environments and check CLI discovery without opening a research dataset. Keep virtual environments outside source submissions.

```powershell
python -m venv .venv-modeling
.\.venv-modeling\Scripts\python.exe -m pip install -r modeling/requirements-ml.txt
.\.venv-modeling\Scripts\python.exe -m pip check
.\.venv-modeling\Scripts\python.exe -B -m modeling.run_phase3b1 --help

python -m venv .venv-dashboard
.\.venv-dashboard\Scripts\python.exe -m pip install -r dashboard/requirements.txt
.\.venv-dashboard\Scripts\python.exe -m pip check
.\.venv-dashboard\Scripts\python.exe -B dashboard/tao_dashboard.py --help
.\.venv-dashboard\Scripts\python.exe -B dynamic/provider.py --help
```

Early analysis scripts import siblings such as `scope` and `phase2a`. Later modules also use the repository root. Make both available in the same Python process for this import check, without modifying the machine environment.

```powershell
.\.venv-analysis\Scripts\python.exe -B -c "import sys; sys.path.insert(0, 'analysis'); import main12, phase2a.quality, analysis.phase5a.tables, analysis.phase5b.analysis, analysis.phase5c.export"
```

The [static builder](../dashboard/) for the earlier training view needs approved private training packages. For an offline demonstration, use only the dedicated synthetic fixture ZIP from the team. Pass its path to `dynamic/tao_demo.py --fixtures` and then to `dynamic/kiem_thu_dynamic.py --fixtures` using the dashboard interpreter. The latter starts a loopback test provider. The [replay builder](../dynamic/) also accepts approved Full24 and operational packages. See the [static Full24 recipe](../dashboard/) for the separate report.

The collector, analysis, modeling and dashboard environments have different pins. Do not install them into one interpreter. The research entry points expect a source checkout. The collector wheel alone does not include the research modules.

## Authorized archive

A public clone contains scripts, a [source inventory](../analysis/phase1/sources.csv), scope metadata and documentation. Data availability depends on access permissions and provider terms. An Actions artifact may expire. Maintain an approved offline archive with source packages, registry, graph inputs, manifests, software revisions and checksum records. Treat generated data and model artifacts as private.

1. Verify the input hashes in a separate recovery workspace. Follow the [Phase 1 record](../analysis/phase1/README.md) for integration. Restore the source snapshot and the corresponding main13 registry before rebuilding the scope.
2. Use the original Phase 1B sequence below only in a disposable copy with the expected private inputs. Keep [the lock timestamp](../analysis/locked_at.txt) and historical evidence intact.
3. Verify the exported grid separately from measurement availability. The calendar grid includes scheduled keys. Fields prefixed with `collector13_raw_` describe the original collector.
4. Restore the approved 12-direction release and [training transformations](../analysis/phase2a/README.md). The [training exploration](../analysis/phase2b/README.md) and [early statistics](../analysis/phase3a/README.md) are distinct from the final full-period study.
5. Use archived evaluation records for review. Never rerun a one-time evaluation, create a replacement registry or change a frozen winner to regenerate a report.

```powershell
.\.venv-analysis\Scripts\python.exe -B analysis/scope.py
.\.venv-analysis\Scripts\python.exe -B analysis/main12.py
.\.venv-analysis\Scripts\python.exe -B analysis/test_main12.py -v
.\.venv-analysis\Scripts\python.exe -B analysis/plot_scope.py
```

## Internal verification dependencies

The [full-period builder](../analysis/phase5a/inputs.py) checks the Phase 1B manifest and prior analytical outputs. Its checks also need locked evaluation evidence, registry files and earlier comparison tables. The [statistical reader](../analysis/phase5b/core.py) verifies the frozen output inventory and reference tables. Phase 5 scripts resolve imports from the repository root and the `analysis` search path.

[Export checks](../analysis/phase5c/test_export.py) require approved Phase 4 summary packages, the separate observed-session package and the reviewed dashboard validator. [Packaging](../analysis/phase5c/package.py) also needs internal handoff text. Compare versions and hashes before use. Changes in the environment can alter serialization or rendering. Preserve original evidence and investigate any mismatch rather than replacing a pin.
