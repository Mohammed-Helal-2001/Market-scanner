@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PYTHON=%~dp0venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Creating the project virtual environment...
    py -3 -m venv "%~dp0venv"
    if errorlevel 1 goto :error
)

"%PYTHON%" -c "import flask, requests, dotenv, reportlab, firecrawl, arabic_reshaper, bidi" >nul 2>nul
if errorlevel 1 (
    echo Installing required packages. This may take a few minutes...
    "%PYTHON%" -m pip install --upgrade pip
    if errorlevel 1 goto :error
    "%PYTHON%" -m pip install -r "%~dp0backend\requirements.txt"
    if errorlevel 1 goto :error
)

"%PYTHON%" -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:5000/api/health', timeout=1)" >nul 2>nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:5000"
    exit /b 0
)

echo Starting OpportunityIQ at http://127.0.0.1:5000
cd /d "%~dp0backend"
"%PYTHON%" app.py
set "APP_EXIT=%ERRORLEVEL%"
cd /d "%~dp0"
if not "%APP_EXIT%"=="0" goto :error
exit /b 0

:error
echo.
echo Market Scanner could not start. Check the message above and confirm Python 3 is installed.
echo For AI analysis, configure backend\.env with your DeepSeek API key.
pause
exit /b 1
