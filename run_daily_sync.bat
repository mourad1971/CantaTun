@echo off
cd /d "C:\Users\DELL\Desktop\bvmt_app\bvmt_app"
if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" daily_sync.py
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" daily_sync.py
) else (
    python daily_sync.py
)
