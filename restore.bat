@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title ADAPT - Restore Backup

echo ============================================================================
echo   ADAPT - Safe Restore Utility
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
    echo [ERROR] Docker Engine is not running. Start Docker Desktop first.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] .env file not found. Run start.bat once before restoring.
    pause
    exit /b 1
)

set "TARGET_DIR=%~1"
if not defined TARGET_DIR (
    if exist "backups" (
        echo Available backups:
        dir /b /ad "backups"
        echo.
    )
    set /p "TARGET_DIR=Enter full path or folder name under backups\ (e.g. adapt_backup_...): "
)

if not exist "%TARGET_DIR%" (
    if exist "backups\%TARGET_DIR%" (
        set "TARGET_DIR=%CD%\backups\%TARGET_DIR%"
    ) else (
        echo [ERROR] Backup directory not found: %TARGET_DIR%
        pause
        exit /b 1
    )
)

if not exist "%TARGET_DIR%\adapt_database.sql" (
    echo [ERROR] Missing adapt_database.sql inside %TARGET_DIR%
    pause
    exit /b 1
)

echo.
echo [WARNING] Restoring will REPLACE current database records and files with:
echo           %TARGET_DIR%
echo.
set /p "CONFIRM=Type RESTORE to proceed: "
if /I not "%CONFIRM%"=="RESTORE" (
    echo Restore cancelled.
    pause
    exit /b 0
)

set "POSTGRES_USER=adapt"
set "POSTGRES_DB=adapt"
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /I "%%A"=="POSTGRES_USER" if not "%%B"=="" set "POSTGRES_USER=%%B"
    if /I "%%A"=="POSTGRES_DB" if not "%%B"=="" set "POSTGRES_DB=%%B"
)
set "POSTGRES_USER=%POSTGRES_USER: =%"
set "POSTGRES_DB=%POSTGRES_DB: =%"

echo [1/4] Stopping backend & frontend so database connections close cleanly...
docker compose stop backend frontend >nul 2>&1
docker compose up -d db >nul

set /a DB_WAIT=0
:wait_db_restore
docker compose exec -T db pg_isready -U "%POSTGRES_USER%" -d "%POSTGRES_DB%" >nul 2>&1
if not errorlevel 1 goto db_ready_restore
set /a DB_WAIT+=2
if !DB_WAIT! GEQ 40 (
    echo [ERROR] Database did not become ready.
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
goto wait_db_restore

:db_ready_restore
echo [2/4] Restoring PostgreSQL database...
docker compose exec -T db psql -U "%POSTGRES_USER%" -d "%POSTGRES_DB%" < "%TARGET_DIR%\adapt_database.sql"
if errorlevel 1 (
    echo [ERROR] Database restore failed!
    pause
    exit /b 1
)

if exist "%TARGET_DIR%\uploads.tar.gz" (
    echo [3/4] Restoring uploaded documents volume...
    docker run --rm -v adapt_uploads:/target -v "%TARGET_DIR%":/backup:ro alpine sh -c "rm -rf /target/* && tar -xzf /backup/uploads.tar.gz -C /target"
)

if exist "%TARGET_DIR%\exports.tar.gz" (
    echo [4/4] Restoring generated exports volume...
    docker run --rm -v adapt_exports:/target -v "%TARGET_DIR%":/backup:ro alpine sh -c "rm -rf /target/* && tar -xzf /backup/exports.tar.gz -C /target"
)

echo.
echo [INFO] Restarting ADAPT services...
docker compose up -d
echo.
echo [OK] Restore complete! Run start.bat to verify health and open ADAPT.
pause
exit /b 0
