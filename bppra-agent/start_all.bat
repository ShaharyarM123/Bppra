@echo off
REM ============================================================
REM  HireLoom full setup - ek baar double-click karein:
REM   1) API server start (website live feed - port 8787)
REM   2) 30-minute auto-run schedule install
REM   3) Abhi ek run (taaza jobs + website par turant data)
REM  Website: webapp folder me `npm run dev` (ya build deploy)
REM ============================================================
cd /d "%~dp0"
if not exist data mkdir data

REM --- 1. Start Backend Dev Servers (Node.js/Express) ---
start "Backend 01-intro" /d "C:\backend\01-intro" cmd /c "npm run dev"
start "Backend 02-moongose" /d "C:\backend\02-moongose" cmd /c "npm run dev"
start "Backend 04-auth" /d "C:\backend\04-authentication" cmd /c "npm run dev"

REM --- 2. Start Frontend Dev Servers ---
start "Frontend 01-moongose" /d "C:\Backendfrontend\01-moongosefrontend" cmd /c "npm run dev"
start "Frontend 03-nextjs" /d "C:\Backendfrontend\03-connectingfrontednextjs" cmd /c "npm run dev"
start "Frontend 02-todoapp" /d "C:\Backendfrontend\02-todoapp" cmd /c "npm run dev"

REM --- 3. API server (Python) (agar pehle se nahi chal raha) ---
netstat -an | findstr ":8787" | findstr "LISTENING" >nul
if errorlevel 1 (
  start "HireLoom API :8787" /min python api_server.py
  echo [OK] API server start ho gaya (port 8787).
) else (
  echo [OK] API server pehle se chal raha hai (port 8787).
)

REM --- 4. 30-minute schedule ---
schtasks /Create /TN "BPPRA-GovJobs-Tracker" /TR "\"%~dp0scheduled_run.bat\"" /SC MINUTE /MO 30 /F >nul 2>&1
if %errorlevel%==0 (
  echo [OK] Auto-run schedule: har 30 minute.
) else (
  echo [WARN] Schedule nahi bana - install_schedule.bat ko Administrator se chalayein.
)

REM --- 3. Abhi ek run ---
echo.
echo Ek full run ho raha hai (30-60s)...
python main.py --run
echo.
echo ============================================================
echo  Setup done! Website par jobs live aa jayengi.
echo  Band karne ke liye: taskkill /IM python.exe (ya task manager)
echo ============================================================
pause
