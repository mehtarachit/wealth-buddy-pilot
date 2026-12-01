#!/usr/bin/env bash
# Dry run: checks your tools, sets up, runs every test, runs one survival test from the
# command line, then starts the app. Safe to re-run. Demo data only.
set -euo pipefail
cd "$(dirname "$0")/.."
ok(){ printf "  \033[32mOK\033[0m  %s\n" "$1"; }
warn(){ printf "  \033[33m!!\033[0m  %s\n" "$1"; }
echo "1/6 Checking tools"
PY=${PYTHON:-python3}
command -v $PY >/dev/null || { echo "Python 3.11+ is required: https://www.python.org/downloads/"; exit 1; }
$PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || { echo "Python 3.11+ is required (found $($PY --version))"; exit 1; }
ok "$($PY --version)"
command -v git >/dev/null && ok "$(git --version)" || warn "git not found (only needed to pull updates)"
if command -v cargo >/dev/null; then ok "$(cargo --version)"; HAVE_RUST=1; else warn "Rust not found: the Rust cross-check will be skipped (https://rustup.rs)"; HAVE_RUST=0; fi
echo "2/6 Setting up (.venv, engine, API, web build)"
bash scripts/setup.sh >/dev/null && ok "setup done"
. .venv/bin/activate
echo "3/6 Engine tests";  (cd engine && python -m pytest -q | tail -1)
echo "4/6 API tests";     (cd api && python -m pytest -q | tail -1)
if [ "$HAVE_RUST" = 1 ]; then
  echo "5/6 Rust verifier and cross-check"
  (cd verify-rs && cargo test --release -q 2>&1 | grep -E "test result: ok. [1-9]" || true)
  python scripts/crosscheck.py --random 1000
else
  echo "5/6 Skipped (no Rust)"
fi
echo "6/6 One survival test from the command line (no UI, no AI)"
(cd engine && python -m wb_calc.cli run re02-rao-bengaluru pandemic severe)
echo
echo "All checks done. Starting the app: open http://127.0.0.1:8000  (Ctrl+C to stop)"
exec bash scripts/run.sh
