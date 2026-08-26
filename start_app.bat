@echo off
title AI Background Remover Studio ^& Server
cd /d "%~dp0"

echo ========================================================
echo    Starting AI Background Remover (GPU Accelerated)
echo ========================================================

python main.py %*

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Application failed to start.
    pause
)
