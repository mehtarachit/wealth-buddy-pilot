@echo off
REM Dry run for Windows Command Prompt (cmd). Runs scripts\dry_run.ps1, which does the work.
REM Usage (from the repo folder):  scripts\dry_run.cmd
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0dry_run.ps1"
