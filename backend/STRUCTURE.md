# Mapa del backend

Léelo primero si eres nuevo en el repo.

## Árbol de carpetas

```text
backend/
├── README.md              ← Cómo correr la API y endpoints
├── STRUCTURE.md           ← Mapa del código (este archivo)
├── docs/                  ← Arquitectura, datos, decisiones, roadmap
├── pyproject.toml         ← Dependencias (uv)
├── .env.example           ← Variables de entorno de ejemplo
│
├── app/                   ← Código de la aplicación
│   ├── main.py            ← Arranque FastAPI + CORS + seed
│   ├── config.py          ← Configuración (paths, CORS, versión)
│   │
│   ├── core/              ← Infraestructura
│   │   └── database.py    ← SQLAlchemy + SQLite
│   │
│   ├── api/v1/            ← Endpoints HTTP (lo que consume Frontend)
│   │   ├── router.py      ← Registra todas las rutas
│   │   ├── health.py      ← /health, /meta
│   │   ├── cargas.py      ← Subir CSV IPS + estado ETL
│   │   ├── validaciones.py← Data unificada, resumen, export, CRUD
│   │   ├── inferencia.py  ← /inferencia/ml|dl
│   │   └── modelos.py     ← Listado de modelos
│   │
│   ├── schemas/           ← Contratos JSON (request/response) — Pydantic
│   │   ├── carga.py
│   │   ├── validacion.py  ← Misma forma que datos_unificados_validaciones.csv
│   │   ├── inferencia.py
│   │   └── health.py
│   │
│   ├── models/            ← Tablas SQLite (persistencia)
│   │   ├── carga.py
│   │   ├── validacion.py
│   │   └── prediccion.py
│   │
│   ├── services/          ← Lógica de negocio (sin HTTP)
│   │   ├── cargas.py      ← Crear/procesar cargas
│   │   ├── etl.py         ← CSV crudos subidos → formato unificado
│   │   ├── seed.py        ← Carga inicial desde CSV unificado
│   │   ├── validaciones.py← Listar, filtrar, patch, resumen, export
│   │   └── rules.py       ← Banderas y alertas por reglas
│   │
│   └── ml/                ← Machine / Deep Learning
│       ├── port.py        ← PuertoModeloAuditor (contrato para MLE)
│       ├── service.py     ← Llama al modelo + guarda predicciones
│       └── adapters/      ← Implementaciones
│           ├── dummy_ml.py
│           └── dummy_dl.py
│
├── storage/               ← Datos locales (NO es código)
│   ├── auditoria.db       ← SQLite (generado al correr)
│   └── uploads/           ← CSV crudos por carga_id
│
└── tests/                 ← Smoke tests
```

## ¿Dónde tocar según tu rol?

| Rol | Carpeta / recurso |
|-----|-------------------|
| Frontend | `app/api/v1/` + `app/schemas/` + `/docs` |
| Data Engineer | `app/services/etl.py` + `POST /cargas` |
| ML / DL | `app/ml/adapters/` + `app/ml/port.py` |
| BI / Power BI | `GET /api/v1/validaciones/export?format=csv` |

## Datos del proyecto

### Dataset oficial (seed, API, BI, ML)

| Ruta | Uso |
|------|-----|
| `others/data/datos_unificados_validaciones.csv` | **Única fuente de verdad** — estructura de cada registro que expone la API |

Al arrancar el backend, si la BD está vacía, se carga automáticamente este archivo.

### Referencia de carga IPS (solo estructura, no es data del sistema)

| Ruta | Uso |
|------|-----|
| `others/data_entregada_IPS/*.csv` | **Solo documentación** — muestra qué columnas traen los CSV que sube la cajera vía `POST /cargas` |

No se usa como seed ni como dataset de desarrollo. El ETL convierte esos archivos subidos al mismo formato que `datos_unificados_validaciones.csv`.
