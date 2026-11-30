#!/usr/bin/env bash
# Everything CI runs, locally.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] && . .venv/bin/activate
echo "== engine tests";   (cd engine && python -m pytest -q)
echo "== api tests";      (cd api && python -m pytest -q)
echo "== rust tests";     (cd verify-rs && cargo test --release -q && cargo run --release -q -- golden)
echo "== cross-check";    python scripts/crosscheck.py --random 1000
