@echo off
REM ODS Journal Windows Launcher
REM Tries WSL first, then falls back to native Python

REM Check if WSL is available
wsl.exe --list --quiet | findstr /i "ubuntu" >nul 2>&1
if %errorlevel% equ 0 (
    echo Starting ODS Journal via WSL...
    for /f "delims=" %%i in ('wsl.exe -d Ubuntu wslpath -u "%~dp0"') do set "WSL_DIR=%%i"
    wsl.exe -d Ubuntu bash -c "cd '%WSL_DIR%' && ./run.sh"
    goto :end
)

REM Fallback to native Python
echo Starting ODS Journal with native Python...
where py >nul 2>&1
if %errorlevel% equ 0 (
    py -3 server.py
) else (
    python server.py
)

:end