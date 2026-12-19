import sys
import unittest
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from validation_runner.cli import OUT, FLAGS, save, uuid4, configure, safe
    configure()
    safe(OUT, OUT).mkdir(parents=True, exist_ok=True)
    modules = ["validation_runner.test_runner", "validation_runner.test_review",
               "validation_runner.test_analytical"]
    if sys.argv[1:] == []:
        modules.extend(["validation_runner.test_integration", "validation_runner.test_replay"])
    elif sys.argv[1:] != ["--unit"]:
        raise SystemExit("only --unit or no arguments")
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    print("discovered", suite.countTestCases())
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful() and not result.skipped:
        save(OUT, "TEST_RESULTS_" + uuid4().hex + ".json",
             dict(**FLAGS, passed=result.testsRun, skipped=0))
    else:
        sys.exit(1)
