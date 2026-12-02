@echo off
REM Pehli baar: dependencies install (sab FREE - pip packages)
cd /d "%~dp0"
python -m pip install -r requirements.txt
echo.
echo [OK] Dependencies install ho gayin.
echo Ab: run.bat = ek manual check | install_schedule.bat = har 30 minute auto
echo.
pause
