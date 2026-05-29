@echo off
title VDM - Video Download Manager
echo.
echo  VDM - Video Download Manager
echo  ==============================

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Download from https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Install / upgrade yt-dlp silently
echo  Checking dependencies...
pip install -q --upgrade yt-dlp >nul 2>&1

:: Launch app
echo  Starting...
python "%~dp0app.py"
pause
