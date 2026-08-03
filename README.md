# Auditor Médico Basado en IA — Capstone Samsung

Sistema para que una IPS valide **historia clínica vs prefactura**, detecte inconsistencias y apoye la auditoría con reglas y modelos ML/DL.

## Empieza aquí (5 minutos)

**→ [EMPEZA_AQUI.md](EMPEZA_AQUI.md)** — setup en un comando (Windows, Linux, WSL).

| SO | Comando en `backend/` |
|----|------------------------|
| Linux / WSL / Git Bash | `bash scripts/setup.sh` |
| Windows PowerShell | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |
| Universal | `uv run python -m app.ml.scripts.setup_equipo` |

Los pesos de modelos **no van en Git** (~2 GB). Cada dev los descarga con el script.

| Paso | Qué hacer |
|------|-----------|
| 1 | Setup con la tabla de arriba |
| 2 | Revisa [backend/docs/ARQUITECTURA.md](backend/docs/ARQUITECTURA.md) |
| 3 | Explora Swagger → http://localhost:8000/docs |

## Estructura del repositorio

```text
Capstone_Project/
├── README.md                 ← Estás aquí
├── EMPEZA_AQUI.md            ← Setup backend + frontend en 5 min
├── backend/                  ← API FastAPI (MVP listo)
│   ├── README.md             ← Cómo correr y consumir la API
│   ├── STRUCTURE.md          ← Mapa del código
│   └── docs/                 ← Arquitectura, datos, decisiones, roadmap
├── Frontend/Frontend/        ← UI Angular (dashboard, upload, auditoría)
└── others/
    ├── data/                 ← Dataset oficial unificado
    └── data_entregada_IPS/   ← Solo referencia: estructura de carga IPS
```

## Equipo y responsabilidades

| Rol | Qué construye | Documentación clave |
|-----|---------------|-------------------|
| **Backend** | API, ETL, persistencia, contratos ML | [backend/README.md](backend/README.md), [backend/docs/README.md](backend/docs/README.md) |
| **Frontend** | UI para auditor (dashboard, upload, detalle) | [Frontend/Frontend/README.md](Frontend/Frontend/README.md) |
| **ML / DL** | Modelos de detección de inconsistencias | [backend/app/ml/README.md](backend/app/ml/README.md) |
| **Data / BI** | Looker Studio, Reportes, Calidad y transformación de datos IPS | [others/data/README.md](others/data/README.md) |
| **Cybersecurity / PM** | Seguridad, gestión de riesgos, alcance | [Security/README.md](Security/README.md) |

## Arranque rápido (backend + frontend)

**Backend** (puerto 8000):

```bash
cd backend
bash scripts/setup.sh
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend** (puerto 4200; en otra terminal):

```bash
cd Frontend/Frontend
npm install
npm start
```

| Recurso | URL |
|---------|-----|
| App Angular | http://localhost:4200 |
| App en Vercel (producción) | https://auditor-medico-kamui.vercel.app |
| Swagger (contrato API) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| Metadata | http://localhost:8000/api/v1/meta |

Al primer arranque, si la base está vacía, se carga `others/data/datos_unificados_validaciones.csv`.

**Base de datos:** por defecto el backend usa Neon Postgres (`DATABASE_URL` en `backend/.env`). Puedes volver a SQLite local descomentando la URL `sqlite:///...` en ese archivo.

Guía completa → [backend/docs/DEPLOY_PRODUCCION.md](backend/docs/DEPLOY_PRODUCCION.md)

### Variables en Vercel (Settings → Environment Variables)

| Variable | Cuándo | Ejemplo |
|----------|--------|---------|
| `API_URL` | Al tener URL AWS | `https://api.tudominio.com/api/v1` |
| `HEALTH_URL` | Opcional | `https://api.tudominio.com/health` |

### Variables en AWS (backend / Docker)

| Variable | Valor |
|----------|-------|
| `CORS_ORIGINS` | `https://auditor-medico-kamui.vercel.app,http://localhost:4200` |
| `DATABASE_URL` | Postgres (Supabase/Neon), no SQLite |
| Imagen | `ghcr.io/team-kamui/medic-auditor-api` (CI en push a `main` si cambia `backend/`) |

El monorepo incluye `vercel.json` en la raíz (build en `Frontend/Frontend/`). Cada push a `main` redeploya el frontend si Git está conectado en Vercel.

## Datos: regla de oro

| Carpeta | ¿Es data del sistema? | Uso |
|---------|----------------------|-----|
| `others/data/datos_unificados_validaciones.csv` | **Sí** | Seed, API, BI, ML — única fuente de verdad |
| `others/data_entregada_IPS/` | **No** | Solo ver qué columnas traen los CSV que sube la cajera |

Más detalle → [backend/docs/DATOS.md](backend/docs/DATOS.md).

## Tests

```bash
cd backend
uv run pytest
```

## Índice de documentación

| Documento | Contenido |
|-----------|-----------|
| [backend/docs/ARQUITECTURA.md](backend/docs/ARQUITECTURA.md) | Flujo end-to-end y componentes |
| [backend/docs/DATOS.md](backend/docs/DATOS.md) | Datasets, columnas clave, reglas |
| [backend/docs/DECISIONES.md](backend/docs/DECISIONES.md) | Por qué se eligió cada cosa |
| [backend/docs/ROADMAP.md](backend/docs/ROADMAP.md) | Qué falta por hacer |
| [backend/README.md](backend/README.md) | Endpoints, ejemplos, consumidores |
| [backend/STRUCTURE.md](backend/STRUCTURE.md) | Mapa del código backend |
| [others/data/README.md](others/data/README.md) | Dataset unificado oficial |
| [others/data_entregada_IPS/README.md](others/data_entregada_IPS/README.md) | Formato de archivos de carga IPS |
