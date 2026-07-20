@echo off
cd /d "%~dp0"
echo Scanning the KSE-100 for signals... this takes a few minutes.
echo.
python screener.py
echo.
echo Done. Results saved to screener_results.csv in this folder.
pause
