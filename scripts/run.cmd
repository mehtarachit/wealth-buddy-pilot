@echo off
REM Start the API + app on http://127.0.0.1:8000 (after one dry run or setup).
cd /d "%~dp0.."
.venv\Scripts\python.exe scripts\build_web.py
.venv\Scripts\uvicorn.exe wb_api.main:app --app-dir api --host 127.0.0.1 --port 8000
