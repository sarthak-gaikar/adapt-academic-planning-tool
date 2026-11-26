# =============================================================================
# ADAPT Backend Dockerfile — Multi-stage Production Build (Python 3.11)
# Build context: repository root (.) so both backend/ and data/ are available
# =============================================================================

FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY backend/requirements.txt /build/requirements.txt
# Exclude test-only packages from the production container
RUN grep -vE "^(pytest|pytest-asyncio|pytest-cov)" /build/requirements.txt > /build/requirements.prod.txt \
    && pip install --upgrade pip \
    && pip install -r /build/requirements.prod.txt


# -----------------------------------------------------------------------------
# Final Runtime Stage
# -----------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Runtime shared library for psycopg2 / PostgreSQL client support
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv

# Copy backend source, migrations, seed script, and institutional knowledge base
COPY backend/app /app/app
COPY backend/alembic.ini /app/alembic.ini
COPY backend/alembic /app/alembic
COPY backend/seed_data.py /app/seed_data.py
COPY backend/entrypoint.py /app/entrypoint.py
COPY backend/knowledge_base /app/knowledge_base

# Bundle static academic JSON knowledge base (POs, PIs, Bloom taxonomy)
COPY data/knowledge_base /app/data/knowledge_base

# Ensure persistent mount directories exist
RUN mkdir -p /app/uploads /app/exports /app/logs

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=25s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["python", "entrypoint.py"]
