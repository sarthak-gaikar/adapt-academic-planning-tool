# ADAPT — One-Click Windows Deployment Guide

This guide explains how faculty and administrators can run **ADAPT** on any Windows 10/11 computer with **no manual Python, Node.js, or PostgreSQL installation**.

---

## 1. One-Time Prerequisites

1. **Windows 10 or Windows 11 (64-bit)** with virtualization enabled in BIOS (standard on modern PCs).
2. **Docker Desktop for Windows**:
   - Download from: https://www.docker.com/products/docker-desktop/
   - Run the installer and keep **Use WSL 2 instead of Hyper-V** checked.
   - Restart Windows if prompted.
   - Open Docker Desktop once after installation and accept the license agreement.

> You do **not** need to install Python, Node.js, Nginx, or PostgreSQL separately—everything runs inside Docker containers.

---

## 2. First Launch

1. Copy or extract the `ADAPT` project folder onto the Windows computer.
2. Double-click **`start.bat`**.
3. On the **first run only**, `start.bat` will automatically:
   - Start Docker Desktop if it is not already running and wait for Docker Engine.
   - Create your local `.env` configuration file from `.env.example` with freshly generated cryptographic secrets (`SECRET_KEY`, `JWT_SECRET_KEY`, and `POSTGRES_PASSWORD`).
   - Prompt you to enter your **Google Gemini API Key** (recommended for RAG embeddings + Gemini generation) and optionally your **Groq API Key**. You can also press **Enter** to skip and configure keys in `.env` later.
   - Build the production containers (`db` with PostgreSQL 16 + `pgvector`, `backend` FastAPI, and `frontend` Nginx).
   - Wait for PostgreSQL health checks, automatically run Alembic database migrations, seed NBA Program Outcomes and institutional Performance Indicators (`backend/knowledge_base/institutional/po_pi_mapping.pdf`), and index the institutional RAG knowledge base safely without duplicates.
   - Open **http://localhost:5173** automatically in your browser.

### Default Demo Credentials
- **Email:** `faculty@university.edu`
- **Password:** `Password123!`

> **Security Tip:** After signing in for the first time, create your own faculty account or update credentials, and never commit or share your `.env` file.

---

## 3. Subsequent Launches

- Simply double-click **`start.bat`**.
- Cached Docker images and existing persistent volumes are reused, so startup takes only a few seconds.
- Already-ingested institutional knowledge base PDFs are detected via SHA-256 hash and skipped automatically (zero duplicate chunks).

---

## 4. Stopping ADAPT Safely

- Double-click **`stop.bat`**.
- This runs `docker compose down` (without deleting volumes).
- All PostgreSQL records, RAG embeddings, uploaded syllabi, and generated DOCX exports remain safely stored in Docker named volumes (`adapt_pgdata`, `adapt_uploads`, `adapt_exports`, `adapt_logs`).

---

## 5. Backing Up Your Data

Double-click **`backup.bat`** at any time (whether ADAPT is running or stopped).

It creates a timestamped folder inside `backups\adapt_backup_YYYYMMDD_HHMMSS\` containing:
- `adapt_database.sql` — Full PostgreSQL + pgvector SQL dump
- `adapt_database.dump` — PostgreSQL custom archive dump
- `uploads.tar.gz` — All uploaded syllabi and reference documents (`adapt_uploads` volume)
- `exports.tar.gz` — All generated DOCX question papers, assignments, and reports (`adapt_exports` volume)

---

## 6. Restoring From a Backup

1. Double-click **`restore.bat`** (or run `restore.bat "backups\adapt_backup_YYYYMMDD_HHMMSS"` from Command Prompt).
2. Select or enter the backup folder name when prompted and type `RESTORE` to confirm.
3. `restore.bat` cleanly pauses the backend/frontend, restores the PostgreSQL database and both file volumes, and restarts the stack.
4. Run **`start.bat`** to verify health checks and reopen ADAPT.

---

## 7. Safe Updates

To update ADAPT to a newer code version without losing any courses, questions, or documents:

- Double-click **`update.bat`** (or run `docker compose up -d --build` after replacing/pulling files).
- Container images rebuild while all named volumes (`adapt_pgdata`, `adapt_uploads`, `adapt_exports`, `adapt_logs`) stay untouched, and Alembic migrations run automatically on boot.

---

## 8. Troubleshooting

| Symptom | Cause & Fix |
|---|---|
| **"Docker Desktop is not installed"** | Install Docker Desktop for Windows from docker.com, restart Windows, and double-click `start.bat` again. |
| **"Docker Engine did not become ready"** | Open Docker Desktop manually, accept any WSL 2 / Windows virtualization prompts (run `wsl --update` in PowerShell if asked), wait for the whale icon in the tray to stop animating, then rerun `start.bat`. |
| **Port `5173` or `8000` already in use** | Edit `.env` and change `ADAPT_PORT=5174` (and add `http://localhost:5174` to `CORS_ORIGINS`) or `BACKEND_PORT=8001`, then run `start.bat`. |
| **Locked AI models or RAG embedding skipped** | Open `.env`, add your `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY`, or `CLAUDE_API_KEY`, save the file, and run `start.bat` to apply changes and index the institutional knowledge base. |
| **Checking live container logs** | Open Command Prompt in the ADAPT folder and run `docker compose logs -f backend` or `docker compose ps`. |
