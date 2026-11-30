#!/usr/bin/env bash
# One-time local setup: Python venv with the engine + API, Rust verifier build, web build.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
$PY -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip -q
pip install -q -e "engine[test]" -r api/requirements-dev.txt
if command -v cargo >/dev/null 2>&1; then
  (cd verify-rs && cargo build --release -q)
else
  echo "Rust not found: skipping the verifier build (install from https://rustup.rs to run the cross-check)."
fi
python scripts/build_web.py
echo
echo "Setup done. Next:"
echo "  . .venv/bin/activate"
echo "  bash scripts/run.sh          # API + app on http://127.0.0.1:8000"
echo "  bash scripts/test_all.sh     # engine, API, Rust and cross-check"
