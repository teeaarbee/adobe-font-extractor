@echo off
rem Double-click to run Font Grab on Windows.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 fontgrab.py
) else (
    python fontgrab.py
)
if errorlevel 1 echo.
pause
