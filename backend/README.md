# Backend — Auditor Médico API

## Setup

```bash
cd backend
bash scripts/setup.sh   # o scripts\setup.ps1 en Windows
uv run python -m app.ml.scripts.verificar_setup
```

Requisitos: Python 3.13+, [uv](https://docs.astral.sh/uv/).

## Arranque

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

| Recurso | URL |
|---------|-----|
| Swagger | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

Si la BD está vacía, se siembra con `others/data/datos_unificados_validaciones.csv`.

## Datos

| Qué | Dónde |
|-----|-------|
| Dataset oficial | `others/data/datos_unificados_validaciones.csv` |
| Referencia carga IPS | `others/data_entregada_IPS/` (solo columnas; no es seed) |

## Endpoints

| Método | Ruta | Uso |
|--------|------|-----|
| GET | `/health` | Salud |
| POST | `/api/v1/cargas` | Subir CSV IPS (ETL en background) |
| POST | `/api/v1/cargas/unificado` | Subir CSV unificado |
| GET | `/api/v1/cargas` / `/{id}` | Historial / estado |
| GET | `/api/v1/validaciones` | Lista paginada (filtros) |
| GET | `/api/v1/validaciones/resumen` | KPIs |
| GET | `/api/v1/validaciones/export` | CSV/JSON con IA |
| GET | `/api/v1/validaciones/export/completo` | Export de todas las cargas |

`POST /cargas` espera: `pacientes.csv`, `atenciones.csv`, `historia_clinica.csv`, `prefactura.csv` (+ opcional `cruce_validacion.csv`).

```bash
curl -o validaciones.csv "http://localhost:8000/api/v1/validaciones/export?format=csv"
```

El export enriquece cada fila con alertas multi-label (`CODIGO_NO_COINCIDE`, `DIAGNOSTICO_NO_RELACIONADO`, etc.). Detalle → [`app/ml/README.md`](app/ml/README.md).

## Docker

`uv sync` en el host instala **torch+CUDA**. La imagen de EC2 fuerza **torch+cpu** (sin wheels nvidia) para no tumbar CI/disco.

Desde la **raíz del monorepo**:

```bash
docker build -f backend/Dockerfile -t medic-auditor-api .
```

Imagen CI: `ghcr.io/team-kamui/medic-auditor-api`  
Compose: [`docker-compose.prod.yml`](docker-compose.prod.yml)  
Deploy: [`docs/DEPLOY_PRODUCCION.md`](docs/DEPLOY_PRODUCCION.md)

## Tests

```bash
uv run pytest
./scripts/test_e2e_carga.sh   # carga 4 CSV → ETL → export
```

Mapa del código → [`STRUCTURE.md`](STRUCTURE.md)
