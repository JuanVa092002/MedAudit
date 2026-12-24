# syntax=docker/dockerfile:1
# Build from monorepo root:
#   docker build -f backend/Dockerfile -t medic-auditor-api .
#
# Runtime layout mirrors the repo so Path() resolution in app.config stays valid:
#   /opt/auditor/backend/app/...
#   /opt/auditor/others/data/...

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder

WORKDIR /opt/auditor/backend

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY backend/pyproject.toml backend/uv.lock ./

# Local/dev resuelve torch+cu130; en la imagen de EC2 forzamos torch+cpu
# (sin wheels nvidia ~4–6 GB). El lock sigue siendo CUDA para `uv sync` en el host.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project --no-install-package torch \
    && uv pip install --python /opt/auditor/backend/.venv/bin/python \
        "torch>=2.6.0" --index-url https://download.pytorch.org/whl/cpu

COPY backend/app ./app


FROM python:3.13-slim-bookworm AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        gosu \
        libgomp1 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --create-home --home-dir /home/app app

WORKDIR /opt/auditor/backend

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY --from=builder /opt/auditor/backend/.venv /opt/auditor/backend/.venv
COPY backend/app ./app
COPY backend/pyproject.toml backend/uv.lock ./
COPY backend/scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# Seed + catálogo CUPS (pesos DL se montan o descargan en el host/volumen)
COPY others/data/datos_unificados_validaciones.csv /opt/auditor/others/data/datos_unificados_validaciones.csv
COPY others/data/cups.csv /opt/auditor/others/data/cups.csv

# Validación de archivos subidos
COPY Security/__init__.py /opt/auditor/Security/__init__.py
COPY Security/config /opt/auditor/Security/config
COPY Security/validation /opt/auditor/Security/validation

RUN mkdir -p \
        /opt/auditor/backend/storage/uploads \
        /opt/auditor/others/data/cups_retrieval/pairwise_definitivo/modelo \
        /opt/auditor/backend/app/ml/models \
    && chmod +x /usr/local/bin/docker-entrypoint.sh \
    && chown -R app:app /opt/auditor

ENV PATH="/opt/auditor/backend/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_HOME=/opt/auditor/backend \
    # Defaults de producción (override con env / compose)
    STORAGE_DIR=/opt/auditor/backend/storage \
    UPLOADS_DIR=/opt/auditor/backend/storage/uploads \
    SEED_CSV_PATH=/opt/auditor/others/data/datos_unificados_validaciones.csv \
    DOWNLOAD_MODELS=0

USER root

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
