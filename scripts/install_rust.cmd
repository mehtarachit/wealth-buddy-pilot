@echo off
REM Optional: installs Rust for the independent Python-vs-Rust cross-check (M1-12).
REM Usage (from the repo folder, in cmd):  scripts\install_rust.cmd
REM Uses the GNU toolchain, which brings its own linker, so Visual Studio Build Tools are NOT needed.
setlocal
cd /d "%~dp0.."
set "CARGO_BIN=%USERPROFILE%\.cargo\bin"
if exist "%CARGO_BIN%\rustup.exe" goto have_rustup
where winget >nul 2>nul
if errorlevel 1 (
  echo winget was not found. Install "App Installer" from the Microsoft Store,
  echo or download and run rustup-init.exe from https://rustup.rs , then run this script again.
  exit /b 1
)
echo 1/4 Installing rustup with winget
winget install --id Rustlang.Rustup -e --accept-source-agreements --accept-package-agreements
if not exist "%CARGO_BIN%\rustup.exe" (
  echo Rust did not finish installing. Close this window, open a new cmd window and run this script again.
  exit /b 1
)
:have_rustup
set "PATH=%CARGO_BIN%;%PATH%"
echo 2/4 Installing the Rust GNU toolchain (no Visual Studio needed)
rustup toolchain install stable-x86_64-pc-windows-gnu --profile minimal
if errorlevel 1 exit /b 1
rustup default stable-x86_64-pc-windows-gnu
cargo --version
echo 3/4 Building the Rust verifier and running its tests
pushd verify-rs
cargo test --release
if errorlevel 1 ( popd & exit /b 1 )
cargo build --release
popd
echo 4/4 Python-vs-Rust cross-check
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" scripts\crosscheck.py --random 1000
) else (
  echo .venv not found: run scripts\dry_run.cmd first, then run this script again for the cross-check.
)
echo.
echo Done. Open a NEW cmd window so that cargo is on PATH there too.
endlocal
