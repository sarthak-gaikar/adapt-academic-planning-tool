@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title ADAPT - One-Click Launcher

echo ============================================================================
echo   ADAPT - AI-Driven Academic Planning ^& Assessment Tool
echo   Production One-Click Launcher
echo ============================================================================
echo.

:: ----------------------------------------------------------------------------
:: 1. Verify Docker CLI & Docker Compose v2
:: ----------------------------------------------------------------------------
where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Desktop is not installed or not in PATH.
    echo.
    echo   One-Time Setup Required:
    echo   1. Download Docker Desktop for Windows:
    echo      https://www.docker.com/products/docker-desktop/
    echo   2. Install with WSL 2 enabled and restart your PC if prompted.
    echo   3. Double-click start.bat again.
    echo.
    pause
    exit /b 1
)

docker compose version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Compose v2 is required.
    echo   Please update Docker Desktop to the latest version and retry.
    echo.
    pause
    exit /b 1
)

:: ----------------------------------------------------------------------------
:: 2. Ensure Docker Desktop Daemon Is Running
:: ----------------------------------------------------------------------------
docker info >nul 2>&1
if errorlevel 1 (
    echo [INFO] Docker Desktop is not running. Attempting to start Docker Desktop...
    set "DOCKER_EXE="
    if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
        set "DOCKER_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    ) else if exist "%LocalAppData%\Programs\Docker\Docker\Docker Desktop.exe" (
        set "DOCKER_EXE=%LocalAppData%\Programs\Docker\Docker\Docker Desktop.exe"
    )

    if defined DOCKER_EXE (
        start "" "!DOCKER_EXE!"
    ) else (
        echo [WARN] Could not locate Docker Desktop executable automatically.
        echo        Please start Docker Desktop manually from the Start Menu.
    )

    echo [WAIT] Waiting for Docker Engine to become ready (up to 90 seconds)...
    set /a DOCKER_WAIT=0
    :wait_docker
    timeout /t 3 /nobreak >nul
    docker info >nul 2>&1
    if not errorlevel 1 goto docker_ready
    set /a DOCKER_WAIT+=3
    if !DOCKER_WAIT! GEQ 90 (
        echo.
        echo [ERROR] Docker Engine did not become ready within 90 seconds.
        echo   Troubleshooting:
        echo   - Open Docker Desktop and check for WSL 2 or virtualization prompts.
        echo   - Ensure Hardware Virtualization is enabled in BIOS.
        echo   - Wait until the Docker icon in the system tray stops animating, then rerun start.bat.
        echo.
        pause
        exit /b 1
    )
    <nul set /p =.
    goto wait_docker
)
:docker_ready
echo [OK] Docker Engine is running.

:: ----------------------------------------------------------------------------
:: 3. Initialize Secure .env Configuration on First Run
:: ----------------------------------------------------------------------------
if not exist ".env" (
    if not exist ".env.example" (
        echo [ERROR] Missing .env.example template. Cannot initialize configuration.
        pause
        exit /b 1
    )
    echo.
    echo [SETUP] First-time launch detected. Creating .env from .env.example...
    copy /Y ".env.example" ".env" >nul

    powershell -NoProfile -Command ^
      "$bytes1 = New-Object byte[] 32; $bytes2 = New-Object byte[] 32; $bytes3 = New-Object byte[] 16;" ^
      "$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create();" ^
      "$rng.GetBytes($bytes1); $rng.GetBytes($bytes2); $rng.GetBytes($bytes3);" ^
      "$s1 = [Convert]::ToHexString($bytes1).ToLower(); $s2 = [Convert]::ToHexString($bytes2).ToLower(); $s3 = [Convert]::ToHexString($bytes3).ToLower();" ^
      "$c = Get-Content '.env' -Raw;" ^
      "$c = $c -replace 'CHANGE_ME_AUTO_GENERATED_ON_FIRST_RUN', $s1;" ^
      "$c = $c -replace 'CHANGE_ME_AUTO_GENERATED_JWT_SECRET', $s2;" ^
      "$c = $c -replace 'POSTGRES_PASSWORD=adapt_db_password', ('POSTGRES_PASSWORD=' + $s3);" ^
      "Set-Content -Path '.env' -Value $c -Encoding UTF8"

    echo [OK] Generated secure application, JWT, and database secrets in .env.
    echo.
    echo ----------------------------------------------------------------------------
    echo   AI API Key Setup (Stored locally in .env only - never shared)
    echo   Press ENTER to skip if you prefer to edit .env manually later.
    echo ----------------------------------------------------------------------------
    set "IN_GEMINI="
    set "IN_GROQ="
    set /p "IN_GEMINI=  Enter your Google Gemini API Key (recommended for RAG + Gemini): "
    set /p "IN_GROQ=  Enter your Groq API Key (optional, fast Llama/OSS models): "

    if defined IN_GEMINI (
        powershell -NoProfile -Command "$k = $env:IN_GEMINI.Trim(); $c = Get-Content '.env' -Raw; $c = $c -replace '(?m)^GEMINI_API_KEY=.*$', ('GEMINI_API_KEY=' + $k); Set-Content '.env' $c -Encoding UTF8"
    )
    if defined IN_GROQ (
        powershell -NoProfile -Command "$k = $env:IN_GROQ.Trim(); $c = Get-Content '.env' -Raw; $c = $c -replace '(?m)^GROQ_API_KEY=.*$', ('GROQ_API_KEY=' + $k); Set-Content '.env' $c -Encoding UTF8"
    )
    if not defined IN_GEMINI (
        if not defined IN_GROQ (
            echo.
            echo [NOTE] No API keys entered yet. ADAPT will still launch, and you can
            echo        add your keys anytime in .env and run start.bat again.
        )
    )
)

:: Determine ports from .env
set "ADAPT_PORT=5173"
set "BACKEND_PORT=8000"
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /I "%%A"=="ADAPT_PORT" if not "%%B"=="" set "ADAPT_PORT=%%B"
    if /I "%%A"=="BACKEND_PORT" if not "%%B"=="" set "BACKEND_PORT=%%B"
)
set "ADAPT_PORT=%ADAPT_PORT: =%"
set "BACKEND_PORT=%BACKEND_PORT: =%"

:: ----------------------------------------------------------------------------
:: 4. Build & Start Containers (Preserving All Volumes)
:: ----------------------------------------------------------------------------
echo.
echo [START] Starting ADAPT services (PostgreSQL + pgvector, FastAPI, React/Nginx)...
echo         (First launch builds container images and may take 2-4 minutes.)
echo.
docker compose up -d --build
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to start ADAPT containers.
    echo   Common causes:
    echo   - Port %ADAPT_PORT% or %BACKEND_PORT% is already used by another application.
    echo   - Internet connection needed to download base Docker images on first run.
    echo   Check logs with: docker compose logs --tail=50
    echo.
    pause
    exit /b 1
)

:: ----------------------------------------------------------------------------
:: 5. Wait for Backend & Frontend Health Checks
:: ----------------------------------------------------------------------------
echo.
echo [WAIT] Waiting for database migrations, institutional KB sync, and health checks...
set /a HEALTH_WAIT=0
:wait_backend
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:%BACKEND_PORT%/api/health' -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto backend_ready
set /a HEALTH_WAIT+=3
if !HEALTH_WAIT! GEQ 120 (
    echo.
    echo [ERROR] Backend did not pass health check within 120 seconds.
    echo   Recent backend logs:
    echo ----------------------------------------------------------------------------
    docker compose logs --tail=30 backend
    echo ----------------------------------------------------------------------------
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
<nul set /p =.
goto wait_backend

:backend_ready
echo.
echo [OK] Backend API and PostgreSQL database are healthy.

set /a FE_WAIT=0
:wait_frontend
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:%ADAPT_PORT%/healthz' -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto frontend_ready
set /a FE_WAIT+=2
if !FE_WAIT! GEQ 40 (
    echo [ERROR] Frontend web server did not respond on port %ADAPT_PORT%.
    docker compose logs --tail=20 frontend
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
goto wait_frontend

:frontend_ready
echo [OK] Frontend Faculty Portal is ready!
echo.
echo ============================================================================
echo   ADAPT is running!
echo.
echo   Portal URL      : http://localhost:%ADAPT_PORT%
echo   API Docs        : http://localhost:%BACKEND_PORT%/docs
echo   Default Login   : faculty@university.edu
echo   Default Password: Password123!
echo.
echo   To stop safely  : Double-click stop.bat   (all data is preserved)
echo   To back up data : Double-click backup.bat
echo ============================================================================
echo.

start "" "http://localhost:%ADAPT_PORT%"
pause
exit /b 0
