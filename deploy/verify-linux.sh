#!/bin/sh
# Linux verification (R43/R44) inside the service image: platform, relate-db import and a native
# store round trip, then the Phase 8 service suite against the in-memory Relate store.
set -eu
cd /app/tests/v2
python - <<'PY'
import platform, relate  # noqa: F401
from importlib.metadata import version
print({"platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
       "relate-db": version("relate-db")})
PY
PYTHONPATH=/app/src UNSPOKEN_TEST_STORE=memory python -m unittest -v test_store test_phase8_service
