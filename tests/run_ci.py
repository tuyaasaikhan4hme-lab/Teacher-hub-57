"""GitHub Actions дээр тестийг ажиллуулж, алдааг хуудсан дээр нь харагдахаар бичнэ."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent)))
engine = "postgres" if os.environ.get("SMART_HUB_TEST_DATABASE_URL") else "sqlite"
for test, trace in (result.errors + result.failures)[:9]:
    print(f"::error title={engine} {test.id().split('.')[-1]}::" + trace[-1800:].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
print(f"::notice title={engine}::ran {result.testsRun}, failed {len(result.failures)}, errors {len(result.errors)}, skipped {len(result.skipped)}")
sys.exit(not result.wasSuccessful())
