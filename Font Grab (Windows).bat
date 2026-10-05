@echo off
rem ======================================================================
rem  Font Grab for Windows - just double-click this file.
rem  If Python is missing, this window offers to install it for you.
rem ======================================================================
setlocal
title Font Grab
cd /d "%~dp0"

echo.
echo  ============================================
echo    FONT GRAB
echo    Copy fonts out of Adobe Fonts and Windows
echo  ============================================
echo.

if not exist "fontgrab.py" goto missing_script

call :find_python
if defined PY goto run
goto no_python


rem ----------------------------------------------------------------------
:run
echo  Python found. Starting Font Grab...
echo.
%PY% fontgrab.py %*
echo.
echo  Font Grab has closed.
goto end


rem ----------------------------------------------------------------------
:missing_script
echo  PROBLEM: the file "fontgrab.py" is not next to this file.
echo.
echo  This usually means the ZIP was opened but not extracted.
echo.
echo  How to fix it:
echo    1. Close this window.
echo    2. Find the ZIP file you downloaded.
echo    3. Right-click it and choose "Extract All...", then "Extract".
echo    4. Open the new folder and double-click this file again.
goto end


rem ----------------------------------------------------------------------
:no_python
echo  Font Grab needs a free program called Python, and it is not
echo  installed on this PC yet. This is a one-time setup.
echo.
where winget >nul 2>nul
if errorlevel 1 goto manual_install

echo    1 = Install Python for me now  [recommended, takes 1-2 minutes]
echo    2 = Open the Python website, I will install it myself
echo    3 = Quit
echo.
set "CHOICE="
set /p "CHOICE=  Type 1, 2 or 3 and press Enter: "
if "%CHOICE%"=="1" goto auto_install
if "%CHOICE%"=="2" goto manual_install
goto end


rem ----------------------------------------------------------------------
:auto_install
echo.
echo  Installing Python. Please wait and do not close this window...
echo  If Windows asks "Do you want to allow this app to make changes",
echo  click Yes.
echo.
winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
echo.
call :find_python
if defined PY goto installed_ok

echo  Python was installed, but this window cannot see it yet.
echo.
echo  Close this window and double-click "Font Grab (Windows).bat" again.
echo  If you get this same message a second time, restart the PC, or
echo  use the manual steps in README.md.
goto end

:installed_ok
echo  Python is installed.
echo.
goto run


rem ----------------------------------------------------------------------
:manual_install
echo.
echo  Opening the Python download page in your browser...
start "" "https://www.python.org/downloads/"
echo.
echo  Follow these steps:
echo.
echo    1. On the web page, click the yellow "Download Python" button.
echo    2. Open the file that downloads.
echo    3. IMPORTANT: at the bottom of the installer, tick the box
echo       "Add python.exe to PATH".
echo    4. Click "Install Now" and wait for "Setup was successful".
echo    5. Close the installer and close this window.
echo    6. Double-click "Font Grab (Windows).bat" again.
goto end


rem ----------------------------------------------------------------------
rem  Sets PY to a working Python 3.8+ command, or leaves it empty.
:find_python
set "PY="
set "CHECK=import sys; sys.exit(0 if sys.version_info[:2] >= (3, 8) else 1)"

py -3 -c "%CHECK%" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto :eof

python -c "%CHECK%" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto :eof

rem Freshly installed Python is not on PATH until a new window is opened,
rem so look in the default install folders too.
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""
if defined PY goto :eof
for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""
goto :eof


rem ----------------------------------------------------------------------
:end
echo.
echo  Press any key to close this window.
pause >nul
endlocal
