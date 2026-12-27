# Congestion forecasting

Nguyễn Gia Hiển implemented model development and comparison. The training workflow uses expanding windows and fold-specific transformations. The separate [selection runner](../analysis/validation_runner/) handles authorization, scoring and candidate selection.

Use the [isolated environment](../docs/reproducibility.md) with requirements-ml.txt. The original experiments used Python 3.13.5. Python 3.11 supports the integration import check.

    python -B -m modeling.run_phase3b1 --help

run_phase2b.py implements early baseline experiments. run_phase3b1.py takes the approved training CSV and an external output directory for experiments. The full modeling tests depend on private training inputs and can fit models. They are outside the public smoke check.

The final fit used 32 features before encoding. Dynamic inputs stop five minutes before the forecast origin in the primary scenario. See [cutoffs and fallback](../docs/methodology.md) and [held-out errors](../docs/results.md). The final model and registries remain private.
