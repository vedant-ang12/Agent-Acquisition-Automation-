@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python -m playwright install chromium
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8000"
set PORT=8000
python -m app.server
