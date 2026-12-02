@echo off
title WhatsApp PDF Assistant
cd /d "%~dp0"

rem ---- Find Python 3.10 or newer ----
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo  Python 3.10 or newer is not installed.
    echo  1. Download it from https://www.python.org/downloads/
    echo  2. In the installer, tick "Add python.exe to PATH"
    echo  3. Run start.bat again
    echo.
    pause
    exit /b 1
)

rem ---- First run: create a private Python environment ----
if not exist ".venv\Scripts\python.exe" (
    echo Setting up for the first time. This takes a few minutes...
    %PY% -m venv .venv || goto :failed
)

rem ---- Install or update packages when requirements.txt changes ----
fc /b requirements.txt ".venv\requirements.installed" >nul 2>nul
if errorlevel 1 (
    echo Installing packages...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
    copy /y requirements.txt ".venv\requirements.installed" >nul
)

rem ---- Open the setup screen ----
echo.
echo  Setup screen: http://localhost:8501
echo  Keep this window open while you use the bot. Close it to stop everything.
echo.
start "" http://localhost:8501
".venv\Scripts\python.exe" -m streamlit run app.py
exit /b 0

:failed
echo.
echo  Setup failed. Check your internet connection and run start.bat again.
pause
exit /b 1
