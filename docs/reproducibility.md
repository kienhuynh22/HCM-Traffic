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
| Modeling | Dedicated environment following the [modeling instructions](https://github.com/HienGuit/HCM-Traffic/blob/88231b19c39300c3450854a1ed3be99dd7e1e11e/modeling/README.md) |
| Static and dynamic dashboards | Separate dashboard environment using the [dashboard dependency file](https://github.com/Banhloc/HCM-Traffic/blob/ee6510a2757abd4f7f726740c096fd749ed460ef/dashboard/requirements.txt) |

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
