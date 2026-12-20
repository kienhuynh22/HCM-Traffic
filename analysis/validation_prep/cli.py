"""PowerShell: python -I -S -B analysis/validation_prep/cli.py"""

import argparse
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from validation_prep.core import FLAGS, Rejected, canonical
    from validation_prep.report import repeat, save
else:
    from .core import FLAGS, Rejected, canonical
    from .report import repeat, save


def main() -> int:
    print(canonical(FLAGS).decode(), flush=True)
    parser = argparse.ArgumentParser(description="SYNTHETIC ONLY", allow_abbrev=False)
    parser.parse_args()
    try:
        result = repeat()
        path = save(result)
    except (Rejected, OSError) as exc:
        print(str(exc) if isinstance(exc, Rejected) else "fixture or report I/O rejected",
              file=sys.stderr)
        return 1
    print("OOF", result["train"]["folds"], "mock labels", result["mock_evaluation"]["labels"])
    print("Run digests", *result["run_sha256"])
    print("Aggregate report", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
