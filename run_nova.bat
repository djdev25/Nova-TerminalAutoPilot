@echo off
:: Set the standalone window title
title Nova: AI-Powered Terminal Auto Pilot

:: Change directory to the folder where this batch script is located
cd /d "%~dp0"

echo ===================================================
echo   Starting Nova: AI-Powered Terminal Auto Pilot...
echo ===================================================
echo.

:: Run Nova's main orchestrator
python orchestrator.py

echo.
echo ===================================================
echo   Nova session ended. Press any key to close.
echo ===================================================
pause > nul
