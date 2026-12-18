"""Explicit suite, no discovery or importing the rest of the repo."""

from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from validation_prep.core import FLAGS, canonical
    from validation_prep import test_contract, test_pipeline

    print(canonical(FLAGS).decode(), flush=True)
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(module)
                               for module in (test_contract, test_pipeline))
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    raise SystemExit(int(not result.wasSuccessful() or bool(result.skipped)))
