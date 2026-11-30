"""CI runner: SDK-independent regression suite; skips fail the gate."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped:
        print('CI requires all regression tests to execute; skipped tests:', file=sys.stderr)
        for test, reason in result.skipped:
            print(f'{test}: {reason}', file=sys.stderr)
    return 0 if result.testsRun and result.wasSuccessful() and not result.skipped else 1

if __name__ == '__main__':
    raise SystemExit(main())
