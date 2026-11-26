"""
ADAPT — Container Startup Entrypoint

1. Waits for database readiness (PostgreSQL / SQLite).
2. Enables pgvector extension (PostgreSQL).
3. Runs Alembic database migrations safely (preserving existing data).
4. Runs idempotent schema check & initial institutional seeding.
5. Launches FastAPI Uvicorn server.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.config import get_settings
from app.database import engine, init_db
from seed_data import seed


async def wait_for_database(max_wait_seconds: int = 60) -> None:
    """Wait until the database accepts connections."""
    settings = get_settings()
    if "sqlite" in settings.database_url.lower():
        return

    deadline = time.time() + max_wait_seconds
    attempt = 0
    while True:
        attempt += 1
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            print("[entrypoint] Database connection established.")
            return
        except Exception as exc:
            if time.time() >= deadline:
                print(f"[entrypoint] ERROR: Database unavailable after {max_wait_seconds}s: {exc}", file=sys.stderr)
                raise
            print(f"[entrypoint] Waiting for database (attempt {attempt})...")
            await asyncio.sleep(2)


def run_alembic_migrations() -> None:
    """Run Alembic migrations safely for both fresh and pre-existing databases."""
    backend_dir = Path(__file__).resolve().parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    settings = get_settings()
    alembic_cfg.set_main_option("sqlalchemy.url", settings.database_url_sync)

    # Check if tables already exist without alembic_version (e.g. legacy create_all DB)
    from sqlalchemy import create_engine
    sync_engine = create_engine(settings.database_url_sync)
    try:
        with sync_engine.connect() as conn:
            if "postgresql" in conn.dialect.name.lower():
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                conn.commit()
            inspector = inspect(conn)
            has_alembic = inspector.has_table("alembic_version")
            has_users = inspector.has_table("users")
    finally:
        sync_engine.dispose()

    if has_users and not has_alembic:
        print("[entrypoint] Existing schema detected without alembic_version — stamping head.")
        command.stamp(alembic_cfg, "head")
    else:
        print("[entrypoint] Applying Alembic database migrations...")
        command.upgrade(alembic_cfg, "head")


async def bootstrap() -> None:
    settings = get_settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.export_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.log_file).parent.mkdir(parents=True, exist_ok=True)

    await wait_for_database(max_wait_seconds=60)
    run_alembic_migrations()
    await init_db()
    await seed()
    await engine.dispose()
    print("[entrypoint] Startup initialization complete.")


if __name__ == "__main__":
    asyncio.run(bootstrap())
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--workers",
            "1",
        ],
    )
