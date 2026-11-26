@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ADAPT - Safe Update

echo ============================================================================
echo   ADAPT - Safe Application Update
echo   (Preserves database, uploaded documents, RAG vectors, and DOCX exports)
echo ============================================================================
echo.

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed or not in PATH.
    pause
    exit /b 1
)

if exist ".git" (
    where git >nul 2>&1
    if not errorlevel 1 (
        echo [1/2] Pulling latest updates from Git...
        git pull --ff-only
        if errorlevel 1 (
            echo [WARN] Git pull could not fast-forward. Continuing with local code rebuild...
        )
    )
)

echo [2/2] Rebuilding and restarting containers (keeping all persistent volumes)...
docker compose up -d --build
if errorlevel 1 (
    echo [ERROR] Container rebuild failed.
    pause
    exit /b 1
)

echo.
echo [OK] ADAPT updated safely! Automatic database migrations ran on startup.
echo      Launching start.bat health check...
echo.
call "%~dp0start.bat"
