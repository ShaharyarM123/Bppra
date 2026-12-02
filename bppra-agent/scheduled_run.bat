@echo off
REM Scheduler ke liye - har 30 minute chalta hai (koi window nahi)
cd /d "%~dp0"
if not exist data mkdir data
pythonw main.py --run >> "data\scheduler.log" 2>&1
