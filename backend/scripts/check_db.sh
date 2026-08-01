#!/usr/bin/env bash
set -euo pipefail

DIR_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAIZ_BACKEND="$(cd "$DIR_SCRIPT/.." && pwd)"

cd "$RAIZ_BACKEND"

if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERROR: DATABASE_URL no está definida"
  exit 1
fi

if [ -z "$DATABASE_URL" ]; then
  echo "ERROR: DATABASE_URL no está definida"
  exit 1
fi

echo "== Verificando conexión a la base de datos..."
echo "URL: ${DATABASE_URL%@*}@***"

uv run --project "$RAIZ_BACKEND" python - "$DATABASE_URL" <<'PY'
import sys
from sqlalchemy import create_engine, text

url = sys.argv[1]

try:
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        print("OK: conexión exitosa")
except Exception as e:
    print(f"ERROR: no se pudo conectar - {e}")
    sys.exit(1)
PY

echo ""
echo "== Consultando atenciones (id_atencion, id_paciente, fecha_atencion_atencion, tipo_atencion_atencion)..."
uv run --project "$RAIZ_BACKEND" python - "$DATABASE_URL" <<'PY'
import sys
from sqlalchemy import create_engine, text

url = sys.argv[1]
engine = create_engine(url, pool_pre_ping=True)

query = text("""
    SELECT id_atencion, id_paciente_atencion, fecha_atencion_atencion,
           tipo_atencion_atencion, diagnostico_principal_cie10_atencion,
           eps_atencion
    FROM validaciones
    LIMIT 10
""")

with engine.connect() as conn:
    rows = conn.execute(query).fetchall()

if not rows:
    print("No hay atenciones en la tabla validaciones")
else:
    print(f"Muestra de {len(rows)} atenciones:")
    print("-" * 80)
    for row in rows:
        print(f"  id_atencion={row[0]!r:20} paciente={row[1]!r:15} fecha={row[2]!r:12} tipo={row[3]!r}")
PY
