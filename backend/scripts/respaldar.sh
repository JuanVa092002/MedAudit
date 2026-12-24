#!/usr/bin/env bash
# Copia de seguridad de la base principal y de la base de cada clínica.
#   ./scripts/respaldar.sh [carpeta_destino]
# Usa DATABASE_URL (del entorno o de backend/.env) y pg_dump dentro de Docker.
set -euo pipefail
umask 077 # las copias contienen datos de pacientes
cd "$(dirname "$0")/.."

imagen=${IMAGEN_PG:-postgres:17-alpine}
red=${RED_DOCKER:-bridge}
url=${DATABASE_URL:-$(grep -E '^DATABASE_URL=' .env | head -1 | cut -d= -f2- | tr -d "\r\"'")}
url=${url/postgresql+psycopg:/postgresql:}
[[ $url == postgresql:* ]] || { echo "DATABASE_URL no es de Postgres." >&2; exit 1; }

destino=${1:-$HOME/respaldos-medaudit}/$(date +%F_%H%M)
mkdir -p "$destino"

base=${url%%\?*}
opciones=${url#"$base"}
servidor=${base%/*}

# La dirección va por variable de entorno para que la clave no se vea en `ps`.
pg() { URL="$1" docker run --rm -i --network "$red" -e URL "$imagen" sh -c "$2"; }

bases=$(pg "$url" 'psql "$URL" -Atc "select datname from pg_database where datname = current_database() or datname like '\''medaudit\_%'\'' order by 1"')
for bd in $bases; do
  pg "$servidor/$bd$opciones" 'pg_dump -Fc --no-owner "$URL"' >"$destino/$bd.dump"
  echo "  $bd → $destino/$bd.dump ($(du -h "$destino/$bd.dump" | cut -f1))"
done
echo "Listo. Para restaurar: pg_restore --no-owner -d \"<url>\" archivo.dump"
