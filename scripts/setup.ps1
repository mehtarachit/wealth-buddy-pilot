# Windows setup (PowerShell). Same steps as scripts/setup.sh.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
# Prefer Python 3.14 (the current release); fall back to the newest Python 3 installed.
$PyVer = "-3.14"
cmd /c "py -3.14 -c exit >nul 2>nul"
if ($LASTEXITCODE -ne 0) { $PyVer = "-3" }
py $PyVer -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip -q
.\.venv\Scripts\pip install -q -e "engine[test]" -r api/requirements-dev.txt
if (Get-Command cargo -ErrorAction SilentlyContinue) { Push-Location verify-rs; cargo build --release -q; Pop-Location }
else { Write-Host "Rust not found: skipping the verifier build (https://rustup.rs)." }
.\.venv\Scripts\python scripts/build_web.py
Write-Host "Setup done. Run: .\.venv\Scripts\uvicorn wb_api.main:app --app-dir api --reload  (then open http://127.0.0.1:8000)"
