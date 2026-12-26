@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment...
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv
    )
    if errorlevel 1 goto :error
)

if not exist ".venv\.voice-detector-deps-v2" (
    echo Installing or updating dependencies. This may take several minutes...
    ".venv\Scripts\python.exe" -m pip install -e ".[test]"
    if errorlevel 1 goto :error
    type nul > ".venv\.voice-detector-deps-v2"
)

".venv\Scripts\python.exe" -m voice_detector
if errorlevel 1 goto :error
exit /b 0

:error
echo.
echo Voice Detector failed to start. See the error above.
pause
exit /b 1
