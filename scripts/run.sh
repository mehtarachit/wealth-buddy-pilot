#!/usr/bin/env bash
# Build the web app and start the API, which also serves the app at /app/.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] && . .venv/bin/activate
python scripts/build_web.py
exec uvicorn wb_api.main:app --app-dir api --host 127.0.0.1 --port "${PORT:-8000}" --reload --reload-dir engine --reload-dir api
