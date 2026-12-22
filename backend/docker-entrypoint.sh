#!/usr/bin/env bash
set -euo pipefail

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Waiting for PostgreSQL…"
  python - <<'PY'
import os
import time

import psycopg

url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
for attempt in range(60):
    try:
        psycopg.connect(url, connect_timeout=3).close()
        print("PostgreSQL is ready")
        break
    except Exception as exc:  # noqa: BLE001
        print(f"  attempt {attempt + 1}: {exc}")
        time.sleep(2)
else:
    raise SystemExit("PostgreSQL was not reachable")
PY
  alembic upgrade head
fi

if [ "${SEED_DEV_DATA:-false}" = "true" ]; then
  echo "Seeding development data…"
  python -m app.seed
fi

exec "$@"
