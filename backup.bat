@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title ADAPT - Backup Database & Files

echo ============================================================================
echo   ADAPT - Safe Backup Utility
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
    echo [ERROR] .env file not found. Run start.bat at least once before backing up.
    pause
    exit /b 1
)

:: Load DB credentials from .env
set "POSTGRES_USER=adapt"
set "POSTGRES_DB=adapt"
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /I "%%A"=="POSTGRES_USER" if not "%%B"=="" set "POSTGRES_USER=%%B"
    if /I "%%A"=="POSTGRES_DB" if not "%%B"=="" set "POSTGRES_DB=%%B"
)
set "POSTGRES_USER=%POSTGRES_USER: =%"
set "POSTGRES_DB=%POSTGRES_DB: =%"

:: Generate ISO timestamp via PowerShell (locale-independent)
for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "Get-Date -Format 'yyyyMMdd_HHmmss'"`) do set "STAMP=%%T"
set "BACKUP_DIR=%CD%\backups\adapt_backup_%STAMP%"
mkdir "%BACKUP_DIR%"

echo [1/4] Ensuring PostgreSQL database container is running...
docker compose up -d db >nul
if errorlevel 1 (
    echo [ERROR] Could not start database container for backup.
    pause
    exit /b 1
)

set /a DB_WAIT=0
:wait_db_backup
docker compose exec -T db pg_isready -U "%POSTGRES_USER%" -d "%POSTGRES_DB%" >nul 2>&1
if not errorlevel 1 goto db_ready_backup
set /a DB_WAIT+=2
if !DB_WAIT! GEQ 40 (
    echo [ERROR] Database did not become ready for backup.
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
goto wait_db_backup

:db_ready_backup
echo [2/4] Backing up PostgreSQL database (%POSTGRES_DB%)...
docker compose exec -T db pg_dump -U "%POSTGRES_USER%" -d "%POSTGRES_DB%" --clean --if-exists > "%BACKUP_DIR%\adapt_database.sql"
if errorlevel 1 (
    echo [ERROR] Database SQL backup failed!
    pause
    exit /b 1
)
docker compose exec -T db pg_dump -U "%POSTGRES_USER%" -d "%POSTGRES_DB%" -Fc > "%BACKUP_DIR%\adapt_database.dump"
if errorlevel 1 (
    echo [WARN] Custom-format dump failed, SQL dump is still available.
)

echo [3/4] Backing up uploaded documents volume (adapt_uploads)...
docker run --rm -v adapt_uploads:/source:ro -v "%BACKUP_DIR%":/backup alpine tar -czf /backup/uploads.tar.gz -C /source .
if errorlevel 1 (
    echo [WARN] Could not archive adapt_uploads volume (may be empty).
)

echo [4/4] Backing up generated exports volume (adapt_exports)...
docker run --rm -v adapt_exports:/source:ro -v "%BACKUP_DIR%":/backup alpine tar -czf /backup/exports.tar.gz -C /source .
if errorlevel 1 (
    echo [WARN] Could not archive adapt_exports volume (may be empty).
)

echo.
echo ============================================================================
echo   [OK] Backup Completed Successfully!
echo   Location: %BACKUP_DIR%
echo.
echo   Contents:
echo     - adapt_database.sql   (Full PostgreSQL + pgvector SQL dump)
echo     - adapt_database.dump  (PostgreSQL custom archive)
echo     - uploads.tar.gz       (Faculty-uploaded syllabi & reference PDFs)
echo     - exports.tar.gz       (Generated DOCX papers & reports)
echo.
echo   To restore later: Run restore.bat "%BACKUP_DIR%"
echo ============================================================================
echo.
pause
exit /b 0
