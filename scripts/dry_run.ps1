# Dry run for Windows PowerShell: checks tools, sets up, runs every test, runs one
# survival test from the command line, then starts the app. Demo data only.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
Write-Host "1/6 Checking tools"
$PyVer = "-3.14"
cmd /c "py -3.14 -c exit >nul 2>nul"
if ($LASTEXITCODE -ne 0) { $PyVer = "-3"; Write-Host "  Python 3.14 not found, using the newest Python 3 (3.14 recommended: winget install --id Python.Python.3.14 -e)" }
py $PyVer -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ is required (3.14 recommended): winget install --id Python.Python.3.14 -e" }
py $PyVer --version
$HaveRust = [bool](Get-Command cargo -ErrorAction SilentlyContinue)
if (-not $HaveRust) { Write-Host "  Rust not found: the Rust cross-check will be skipped (https://rustup.rs)" }
Write-Host "2/6 Setting up (.venv, engine, API, web build)"
& (Join-Path $PSScriptRoot "setup.ps1")
$py = ".\.venv\Scripts\python.exe"
Write-Host "3/6 Engine tests"; Push-Location engine; & "..\$py" -m pytest -q; Pop-Location
Write-Host "4/6 API tests";    Push-Location api;    & "..\$py" -m pytest -q; Pop-Location
if ($HaveRust) {
  Write-Host "5/6 Rust verifier and cross-check"
  Push-Location verify-rs; cargo test --release -q; Pop-Location
  & $py scripts/crosscheck.py --random 1000 --bin verify-rs/target/release/wb-verify.exe
} else { Write-Host "5/6 Skipped (no Rust)" }
Write-Host "6/6 One survival test from the command line"
Push-Location engine; & "..\$py" -m wb_calc.cli run re02-rao-bengaluru pandemic severe; Pop-Location
Write-Host ""
Write-Host "All checks done. Starting the app: open http://127.0.0.1:8000  (Ctrl+C to stop)"
& ".\.venv\Scripts\uvicorn.exe" wb_api.main:app --app-dir api --host 127.0.0.1 --port 8000
