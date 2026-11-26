@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ADAPT - Stop Services

echo ============================================================================
echo   Stopping ADAPT Services (Persistent Data Preserved)
echo ============================================================================
echo.

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed or not in PATH.
    pause
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [INFO] Docker Engine is not running; nothing to stop.
    pause
    exit /b 0
)

:: Note: `docker compose down` stops and removes containers/networks ONLY.
:: Named volumes (adapt_pgdata, adapt_uploads, adapt_exports, adapt_logs) are NEVER deleted.
docker compose down
if errorlevel 1 (
    echo [ERROR] Failed to stop one or more containers.
    pause
    exit /b 1
)

echo.
echo [OK] ADAPT containers stopped safely.
echo      All database records, uploaded syllabi, RAG vectors, and DOCX exports
echo      remain safely stored in Docker volumes.
echo.
pause
exit /b 0
