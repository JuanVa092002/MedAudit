#!/bin/sh
set -eu

PAIRWISE_DIR="${PAIRWISE_MODEL_DIR:-/opt/auditor/others/data/cups_retrieval/pairwise_definitivo/modelo}"
MARKER="${PAIRWISE_DIR}/model.safetensors"
STORAGE="${STORAGE_DIR:-/opt/auditor/backend/storage}"

# Volúmenes Docker suelen ser root: ajustar dueño y bajar a usuario app
if [ "$(id -u)" = "0" ]; then
  mkdir -p "${STORAGE}/uploads" "${PAIRWISE_DIR}"
  chown -R app:app "${STORAGE}" /opt/auditor/others/data/cups_retrieval || true
  exec gosu app "$0" "$@"
fi

mkdir -p "${STORAGE}/uploads" "${PAIRWISE_DIR}"

if [ "${DOWNLOAD_MODELS:-0}" = "1" ] && [ ! -f "${MARKER}" ]; then
  echo "[entrypoint] DOWNLOAD_MODELS=1 y falta pairwise → descargando..."
  uv run --with gdown python -m app.ml.scripts.descargar_modelo_pairwise || {
    echo "[entrypoint] AVISO: no se pudo descargar pairwise; la API arranca sin CODIGO pairwise."
  }
elif [ ! -f "${MARKER}" ]; then
  echo "[entrypoint] AVISO: no hay modelo pairwise en ${PAIRWISE_DIR}."
  echo "  Montá el volumen en EC2 o arrancá con DOWNLOAD_MODELS=1 la primera vez."
fi

exec "$@"
