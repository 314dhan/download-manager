@echo off
title VDM - Install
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

:: Install / upgrade yt-dlp
echo  Installing dependencies...
pip install -q --upgrade yt-dlp
if errorlevel 1 (
    echo [ERROR] Failed to install yt-dlp.
    pause
    exit /b 1
)
echo  [OK] yt-dlp installed.

:: Register vdm:// protocol handler (auto-select option 1)
echo  Registering vdm:// protocol handler...
echo 1 | python "%~dp0app\setup_vdm.py" >nul 2>&1
echo  [OK] Protocol handler registered.

echo.
echo  ============================================
echo   Load the browser extension NOW
echo  ============================================
echo   1. Open Chrome or Edge
echo   2. Go to chrome://extensions (or edge://extensions)
echo   3. Enable Developer mode (top-right toggle)
echo   4. Click "Load unpacked"
echo   5. Select the "browser" folder in this directory
echo.
echo   Once loaded, come back here and press any key.
echo  ============================================
echo.
pause

echo.
echo  Setting up native messaging host...
python "%~dp0app\setup_vdm.py" --setup-native

echo.
echo  ============================================
echo   Installation complete!
echo   Run app\launch.bat to start VDM.
echo  ============================================
echo.
pause
