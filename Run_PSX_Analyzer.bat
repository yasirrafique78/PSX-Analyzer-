@echo off
cd /d "%~dp0"
echo Starting PSX Analyzer...
echo Your browser will open automatically in a few seconds.
echo To stop the app, close this window or press Ctrl+C.
echo.
streamlit run app.py
pause
