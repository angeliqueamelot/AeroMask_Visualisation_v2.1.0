@echo off
title Aeromask Visualization Launcher

:: 1. Navigate to script folder
cd /d "%~dp0"

echo Running Aeromask Visualization...

:: 2. Check if uv is in the global PATH and safely grab its exact absolute path
for /f "delims=" %%I in ('where uv 2^>nul') do (
    set "UV_CMD=%%I"
    goto RunApp
)

:: 3. Check if it is installed but missing from the active PATH
if exist "%USERPROFILE%\.cargo\bin\uv.exe" (
    set "UV_CMD=%USERPROFILE%\.cargo\bin\uv.exe"
    goto RunApp
)
if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "UV_CMD=%USERPROFILE%\.local\bin\uv.exe"
    goto RunApp
)

:: 4. Prompt for installation
echo.
echo [Requirement Missing] The application requires 'uv' (a fast Python manager) to run.
echo You can read more about it here: https://docs.astral.sh/uv/getting-started/installation/
echo.

:: Set default to Y so pressing Enter doesn't crash it
set "choice=Y"
set /p "choice=Would you like to install 'uv' automatically right now? [Y/n]: "

if /I "%choice%"=="N" goto AbortInstall

:: 5. Install uv
echo.
echo [Setup] Downloading and installing 'uv'...
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

echo [Setup] Installation complete!
echo.

:: 6. Force the exact path for the newly installed executable
set "UV_CMD=%USERPROFILE%\.cargo\bin\uv.exe"
goto RunApp

:AbortInstall
echo.
echo Installation aborted. Please install 'uv' manually and run this launcher again.
pause
exit /b

:RunApp
:: 7. Run the application using the guaranteed absolute path
"%UV_CMD%" run src\main.py

:: 8. Catch Python/Runtime errors
if %ERRORLEVEL% neq 0 (
    echo.
    echo [Error] The application closed unexpectedly. (Exit Code: %ERRORLEVEL%)
    pause
)
