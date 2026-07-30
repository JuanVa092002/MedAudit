#!/usr/bin/env bash
# Test end-to-end por shell de la carga de CSV:
#  1) Genera los 4 CSV crudos (sin etiquetas de inconsistencia).
#  2) Arranca la API sobre una BD SQLite temporal (sin seed).
#  3) Sube los 4 CSV por POST /api/v1/cargas.
#  4) Espera a que el ETL termine (estado "lista").
#  5) Exporta el CSV con etiquetas IA + justificación por fila.
#  6) Valida columnas, cobertura y contenido.
#
# Uso: ./scripts/test_e2e_carga.sh   (PUERTO opcional via env)
set -euo pipefail

DIR_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAIZ_BACKEND="$(cd "$DIR_SCRIPT/.." && pwd)"
RAIZ_PROYECTO="$(cd "$RAIZ_BACKEND/.." && pwd)"
PUERTO="${PUERTO:-8137}"
BASE="https://backend.n3vers4ydie.qzz.io/api/v1"
PID=""

SALIDA_E2E="${E2E_SALIDA:-$RAIZ_BACKEND/storage/e2e_output}"
mkdir -p "$SALIDA_E2E"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
CSV_FINAL="$SALIDA_E2E/resultado_con_ia_${TIMESTAMP}.csv"
CSV_LATEST="$SALIDA_E2E/resultado_con_ia_latest.csv"
# Dataset de prueba: others/ está en la raíz del repo, no dentro de backend/
DATA_DIR="${E2E_DATA_DIR:-$RAIZ_PROYECTO/others/data/prueba_pequena/separados}"

# En Windows + Git Bash, /tmp y rutas /d/... no sirven para SQLite de Python.
# Convertimos a ruta Windows con cygpath y resolvemos con pathlib.
E2E_RUN_DIR="$RAIZ_BACKEND/storage/e2e_run_${TIMESTAMP}"
mkdir -p "$E2E_RUN_DIR/storage/uploads"

if command -v cygpath >/dev/null 2>&1; then
  E2E_RUN_DIR_NATIVE="$(cygpath -w "$E2E_RUN_DIR")"
else
  E2E_RUN_DIR_NATIVE="$E2E_RUN_DIR"
fi

mapfile -t E2E_PATHS < <(
  uv run --project "$RAIZ_BACKEND" python - "$E2E_RUN_DIR_NATIVE" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=True)
(root / "storage" / "uploads").mkdir(parents=True, exist_ok=True)
db = root / "e2e_auditoria.db"
storage = root / "storage"
uploads = storage / "uploads"
seed = root / "no_existe_seed.csv"
print(f"sqlite:///{db.as_posix()}")
print(storage.as_posix())
print(uploads.as_posix())
print(seed.as_posix())
print((root / "server.log").as_posix())
PY
)
DATABASE_URL="${E2E_PATHS[0]//$'\r'/}"
STORAGE_DIR="${E2E_PATHS[1]//$'\r'/}"
UPLOADS_DIR="${E2E_PATHS[2]//$'\r'/}"
SEED_CSV_PATH="${E2E_PATHS[3]//$'\r'/}"
SERVER_LOG="${E2E_PATHS[4]//$'\r'/}"

# SERVER_LOG se escribe desde bash; usar ruta Git Bash para redirección
SERVER_LOG_BASH="$E2E_RUN_DIR/server.log"

trap 'if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then kill "$PID" 2>/dev/null || true; fi' EXIT

require() { command -v "$1" >/dev/null 2>&1 || { echo "Falta $1"; exit 1; }; }
require curl
require uv

echo "== 1) Verificar 4 CSV crudos en $DATA_DIR"
for f in pacientes atenciones historia_clinica prefactura; do
  [ -s "$DATA_DIR/$f.csv" ] || { echo "Falta archivo $DATA_DIR/$f.csv"; exit 1; }
  echo "  OK $f.csv"
done

echo "== 2) Arrancar API (BD temporal, sin seed)"
if curl -sf "$BASE/health" >/dev/null 2>&1; then
  echo "(reutilizando API ya activa en el puerto $PUERTO)"
else
  (
    cd "$RAIZ_BACKEND"
    DATABASE_URL="$DATABASE_URL" \
    STORAGE_DIR="$STORAGE_DIR" \
    UPLOADS_DIR="$UPLOADS_DIR" \
    SEED_CSV_PATH="$SEED_CSV_PATH" \
    uv run uvicorn app.main:app --host 127.0.0.1 --port "$PUERTO"
  ) >"$SERVER_LOG_BASH" 2>&1 &
  PID=$!
  for _ in $(seq 1 90); do
    curl -sf "$BASE/health" >/dev/null 2>&1 && break
    sleep 1
  done
  if ! curl -sf "$BASE/health" >/dev/null 2>&1; then
    echo "La API no arrancó en $PUERTO:"
    tail -40 "$SERVER_LOG_BASH"
    exit 1
  fi
fi

echo "== 3) Subir los 4 CSV por POST /api/v1/cargas"
RESP="$(curl -sf \
  -F "pacientes=@$DATA_DIR/pacientes.csv" \
  -F "atenciones=@$DATA_DIR/atenciones.csv" \
  -F "historia_clinica=@$DATA_DIR/historia_clinica.csv" \
  -F "prefactura=@$DATA_DIR/prefactura.csv" \
  "$BASE/cargas")"
CARGA_ID="$(printf '%s' "$RESP" | uv run --project "$RAIZ_BACKEND" python -c 'import json,sys; print(json.load(sys.stdin)["carga_id"])')"
echo "carga_id=$CARGA_ID"

echo "== 4) Esperar fin de ETL (estado lista)"
ESTADO="recibida"
for _ in $(seq 1 90); do
  ESTADO="$(curl -sf "$BASE/cargas/$CARGA_ID" | uv run --project "$RAIZ_BACKEND" python -c 'import json,sys; print(json.load(sys.stdin)["estado"])')"
  [ "$ESTADO" = "lista" ] && break
  if [ "$ESTADO" = "error" ]; then
    echo "ETL terminó en error:"
    curl -sf "$BASE/cargas/$CARGA_ID/errores"
    exit 1
  fi
  sleep 1
done
[ "$ESTADO" = "lista" ] || { echo "ETL agotó el tiempo de espera (estado=$ESTADO)"; exit 1; }

echo "== 5) Exportar CSV con etiquetas IA por fila (se preserva en disco)"
curl -sf -o "$CSV_FINAL" "$BASE/validaciones/export?format=csv&incluir_ia=true"
cp -f "$CSV_FINAL" "$CSV_LATEST"

echo "== 6) Validar el CSV exportado"
uv run --project "$RAIZ_BACKEND" python - "$CSV_FINAL" "$RAIZ_BACKEND" <<'PY'
import csv
import sys
from collections import Counter

sys.path.insert(0, sys.argv[2])
from app.api.v1.validaciones import ORDEN_COLUMNAS_EXPORT

ruta = sys.argv[1]
with open(ruta, encoding="utf-8", newline="") as fh:
    filas = list(csv.DictReader(fh))

requeridas = [
    "CANTIDAD_DISCORDANTE", "NO_FACTURADO", "SIN_SOPORTE_CLINICO", "VALIDADO",
    "DIAGNOSTICO_NO_RELACIONADO", "CODIGO_NO_COINCIDE",
    "alertas", "severidad",
    "justificacion", "accion_recomendada",
]
prohibidas = [
    "flags_cantidad_discordante", "flags_no_facturado", "flags_sin_soporte_clinico",
    "clase_predicha_ia", "confianza_ia", "fuente_ia", "modelo_usado_ia",
    "semaforo_ia", "justificacion_ia", "accion_recomendada_ia",
    "SEMAFORO", "JUSTIFICACION", "ACCION_RECOMENDADA",
    "inconsistencia", "descripcion_inconsistencia", "alerta_principal",
]
binarios_5 = [
    "CANTIDAD_DISCORDANTE", "NO_FACTURADO", "SIN_SOPORTE_CLINICO",
    "DIAGNOSTICO_NO_RELACIONADO", "CODIGO_NO_COINCIDE",
]

if not filas:
    print("ERROR: CSV vacío"); sys.exit(1)

header = list(filas[0].keys())
header_set = set(header)
faltan = [c for c in requeridas if c not in header_set]
sobran = [c for c in prohibidas if c in header_set]
if faltan:
    print("ERROR: faltan columnas requeridas:", faltan); sys.exit(1)
if sobran:
    print("ERROR: columnas prohibidas presentes:", sobran); sys.exit(1)

esperado = [c for c in ORDEN_COLUMNAS_EXPORT if c in header_set]
if header != esperado:
    print("ERROR: el orden de columnas no coincide con ORDEN_COLUMNAS_EXPORT")
    for i, (h, e) in enumerate(zip(header, esperado)):
        if h != e:
            print(f"  primera diferencia en posicion {i}: csv={h!r} esperado={e!r}")
            break
    if len(header) != len(esperado):
        print(f"  longitudes: csv={len(header)} esperado={len(esperado)}")
    sys.exit(1)

sin_just = [f for f in filas if not (f.get("justificacion") or "").strip()]
sin_acc = [f for f in filas if not (f.get("accion_recomendada") or "").strip()]
binarios_invalidos = [
    f for f in filas
    if f.get("DIAGNOSTICO_NO_RELACIONADO") not in {"0", "1"}
    or f.get("CODIGO_NO_COINCIDE") not in {"0", "1"}
]
accion_en_justif = [
    f for f in filas
    if "ACCION" in (f.get("justificacion") or "").upper()
]
contrato_rotos = [
    f for f in filas
    if "sin observaciones" in (f.get("accion_recomendada") or "")
    and any(f.get(c) == "1" for c in binarios_5)
]
validado_inconsistente = [
    f for f in filas
    if f.get("VALIDADO") == "1" and any(f.get(c) == "1" for c in binarios_5)
]
alertas_mal = [
    f for f in filas
    if (f.get("alertas") == "CONSISTENTE") != (not any(f.get(c) == "1" for c in binarios_5))
]
severidad_mal = [
    f for f in filas
    if any(f.get(c) == "1" for c in binarios_5)
    and (f.get("severidad") or "").strip() == ""
]
severidad_mal_none = [
    f for f in filas
    if not any(f.get(c) == "1" for c in binarios_5)
    and (f.get("severidad") or "").strip() != ""
]
sin_obs_legitimo = sum(
    1 for f in filas
    if "sin observaciones" in (f.get("accion_recomendada") or "")
    and not any(f.get(c) == "1" for c in binarios_5)
)

d_no_rel = sum(1 for f in filas if f["DIAGNOSTICO_NO_RELACIONADO"] == "1")
cod_no_co = sum(1 for f in filas if f["CODIGO_NO_COINCIDE"] == "1")
cant_disc = sum(1 for f in filas if f["CANTIDAD_DISCORDANTE"] == "1")
no_fact = sum(1 for f in filas if f["NO_FACTURADO"] == "1")
sin_sop = sum(1 for f in filas if f["SIN_SOPORTE_CLINICO"] == "1")
validados = sum(1 for f in filas if f["VALIDADO"] == "1")
consistentes = sum(1 for f in filas if f.get("alertas") == "CONSISTENTE")

print("total_filas =", len(filas))
print("columnas =", len(header))
print("binarios=1 -> CANTIDAD_DISCORDANTE:", cant_disc,
      "NO_FACTURADO:", no_fact,
      "SIN_SOPORTE_CLINICO:", sin_sop,
      "DIAGNOSTICO_NO_RELACIONADO:", d_no_rel,
      "CODIGO_NO_COINCIDE:", cod_no_co)
print("alertas=CONSISTENTE =", consistentes)
print("filas con 'sin observaciones' en accion_recomendada (las 5=0) =", sin_obs_legitimo)
print("filas con VALIDADO=1 =", validados)

if sin_just or sin_acc or binarios_invalidos:
    print("ERROR: invalidas",
          "sin_just=", len(sin_just),
          "sin_acc=", len(sin_acc),
          "binario_malo=", len(binarios_invalidos))
    sys.exit(1)
if accion_en_justif:
    print("ERROR: 'ACCION' aparece dentro de justificacion en", len(accion_en_justif), "filas")
    sys.exit(1)
if contrato_rotos:
    print("ERROR: filas con inconsistencia activa pero accion_recomendada 'sin observaciones':",
          len(contrato_rotos))
    sys.exit(1)
if validado_inconsistente:
    print("ERROR: VALIDADO=1 con alguna inconsistencia activa:",
          len(validado_inconsistente))
    sys.exit(1)
if alertas_mal:
    print("ERROR: alertas=CONSISTENTE no coincide con ausencia de inconsistencias:",
          len(alertas_mal))
    sys.exit(1)
if severidad_mal:
    print("ERROR: filas con inconsistencia pero severidad vacia:", len(severidad_mal))
    sys.exit(1)
if severidad_mal_none:
    print("ERROR: filas sin inconsistencia pero severidad no vacia:", len(severidad_mal_none))
    sys.exit(1)

if d_no_rel == 0:
    print("ERROR: ninguna fila con DIAGNOSTICO_NO_RELACIONADO=1"); sys.exit(1)

print("OK: CSV multi-label con orden de columnas contractual:", ruta)
PY

echo "== 7) CSV preservados para análisis"
echo "  - Ejecución actual: $CSV_FINAL"
echo "  - Última ejecución: $CSV_LATEST"
