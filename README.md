# Auditor Médico Basado en IA — Capstone Samsung

Sistema para validar **historia clínica vs prefactura**, detectar inconsistencias y apoyar la auditoría con reglas + ML/DL.

## Arranque

**Backend** (puerto 8000):

```bash
cd backend
bash scripts/setup.sh          # Linux / WSL / Git Bash
# powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # Windows
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend** (puerto 4200):

```bash
cd Frontend/Frontend
npm install && npm start
```

| Recurso | URL |
|---------|-----|
| App | http://localhost:4200 |
| Producción (Vercel) | https://auditor-medico-kamui.vercel.app |
| Swagger | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

Los pesos de modelos (~GB) **no van en Git**. El setup los descarga; sin ellos el export con IA degrada a reglas exactas.

Por defecto usa Neon Postgres (`DATABASE_URL` en `backend/.env`). Para SQLite local, descomenta la URL `sqlite:///...` en ese archivo.

## Estructura

```text
├── backend/                 API FastAPI + ML
├── Frontend/Frontend/       UI Angular
├── others/data/             Dataset oficial (seed)
└── others/data_entregada_IPS/   Solo referencia de columnas al subir CSV
```

## Datos

| Archivo | Uso |
|---------|-----|
| `others/data/datos_unificados_validaciones.csv` | **Fuente de verdad** — seed, API, BI, ML |
| `others/data_entregada_IPS/` | Estructura de los CSV que sube la IPS — **no es data del sistema** |

## Producción

- Frontend: Vercel (`API_URL` → URL de la API)
- Backend: imagen `ghcr.io/team-kamui/medic-auditor-api` (CI en push a `main` si cambia `backend/`)
- Guía: [backend/docs/DEPLOY_PRODUCCION.md](backend/docs/DEPLOY_PRODUCCION.md)

## Docs

| Doc | Contenido |
|-----|-----------|
| [backend/README.md](backend/README.md) | Cómo correr la API y endpoints |
| [backend/docs/ARQUITECTURA.md](backend/docs/ARQUITECTURA.md) | Flujo del sistema |
| [backend/docs/DATOS.md](backend/docs/DATOS.md) | Qué CSV usar |
| [backend/docs/DEPLOY_PRODUCCION.md](backend/docs/DEPLOY_PRODUCCION.md) | Deploy EC2 + Vercel |
| [backend/app/ml/README.md](backend/app/ml/README.md) | Enriquecimiento IA |
| [others/data/README.md](others/data/README.md) | Dataset unificado |

```bash
cd backend && uv run pytest
```
