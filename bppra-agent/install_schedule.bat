@echo off
REM Har 30 minute automatic check (Windows Task Scheduler - FREE)
cd /d "%~dp0"
python -c "import yaml" 2>nul
if errorlevel 1 (
  echo Pehle install.bat chalayein!
  pause
  exit /b 1
)
schtasks /Create /TN "BPPRA-GovJobs-Tracker" /TR "\"%~dp0scheduled_run.bat\"" /SC MINUTE /MO 30 /F
if %errorlevel%==0 (
  echo.
  echo [OK] Schedule ban gaya: har 30 minute automatic check.
  echo      Test ke liye: run.bat chalayein.
  echo      Schedule dekhne ke liye: taskschd.msc kholen.
) else (
  echo.
  echo [FAIL] Schedule nahi bana - cmd ko Administrator se chalayein.
)
echo.
pause
