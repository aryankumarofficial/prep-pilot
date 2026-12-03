#!/bin/sh
set -eu

# Compose runs these steps in its migrate service. Render starts one container.
if [ "${RENDER:-}" = "true" ]; then
    alembic upgrade head
    python -m app.seed
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers
