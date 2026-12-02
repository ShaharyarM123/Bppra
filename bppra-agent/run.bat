@echo off
REM BPPRA + Gov Jobs Tracker - one check run
cd /d "%~dp0"
python main.py --run
echo.
pause
