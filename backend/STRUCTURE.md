# Mapa del backend

Léelo primero si eres nuevo en el repo.

## Árbol de carpetas

```text
backend/
├── README.md              ← Cómo correr la API y endpoints
├── STRUCTURE.md           ← Mapa del código (este archivo)
├── docs/                  ← Arquitectura, datos, decisiones, roadmap, inferencia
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
│   │   ├── validaciones.py← Data unificada, resumen, export (con IA), CRUD
│   │   ├── inferencia.py  ← /inferencia/ml|dl|semantica + status
│   │   ├── codificacion.py← POST /codificacion/predecir (codificación CUPS automática)
│   │   └── modelos.py     ← Listado de modelos registrados
│   │
│   ├── schemas/           ← Contratos JSON (request/response) — Pydantic
│   │   ├── carga.py
│   │   ├── validacion.py  ← Misma forma que datos_unificados_validaciones.csv
│   │   ├── inferencia.py
│   │   ├── codificacion.py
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
│   │   ├── rules.py       ← Banderas estructurales por reglas
│   │   └── explainer.py   ← Plantillas de justificación (sin LLM)
│   │
│   └── ml/                ← Machine / Deep Learning
│       ├── port.py        ← PuertoModeloDl (contrato para adapters DL)
│       ├── service.py     ← Orquestación + enriquecimiento IA del export
│       ├── registry.py    ← Registro de adapters DL
│       ├── knowledge.py   ← Capa de conocimiento CIE-10/CUPS (determinística)
│       ├── zeroshot_classifier.py  ← Clasificador diagnóstico↔procedimiento
│       ├── adapters/      ← Implementaciones DL (RoBERTa, BETO, DistilBERT, BERT español)
│       ├── codificacion/  ← TextCNN + BETO fine-tuned (codificación CUPS automática)
│       ├── evaluation/    ← Runner de evaluación de modelos
│       ├── metrics/       ← Métricas de clasificación
│       └── scripts/       ← descarga/evaluación/verificación de modelos
│
├── storage/               ← Datos locales (NO es código, gitignored)
│   ├── auditoria.db       ← SQLite (generado al correr)
│   ├── uploads/           ← CSV crudos por carga_id
│   └── e2e_output/        ← CSV exportado por el test E2E (con IA)
│
├── scripts/               ← Setup + utilidades de shell/python
│   ├── setup.sh/.bat/.ps1 ← Setup del entorno del equipo
│   ├── generar_csvs_carga.py  ← Genera los 4 CSV crudos desde el unificado
│   └── test_e2e_carga.sh  ← Test E2E: carga 4 CSV → ETL → export con IA
│
└── tests/                 ← Pruebas (pytest)
    ├── test_smoke.py               ← Humo de la API
    ├── test_zeroshot_classifier.py ← Clasificador + KB
    ├── test_diagnostico_no_relacionado.py ← KB de relaciones (28 casos)
    ├── test_codificacion_dl.py      ← Dataset/TextCNN/métricas/servicio
    └── test_validaciones_ia.py      ← Enriquecimiento IA + síntesis alertas/severidad
```

## ¿Dónde tocar según tu rol?

| Rol | Carpeta / recurso |
|-----|-------------------|
| Frontend | `app/api/v1/` + `app/schemas/` + `/docs` |
| Data Engineer | `app/services/etl.py` + `POST /cargas` |
| ML / DL | `app/ml/adapters/` (DL) + `app/ml/codificacion/` (capstone DL) + `app/ml/port.py` |
| Reglas / conocimiento clínico | `app/services/rules.py` (estructurales) + `app/ml/knowledge.py` (semánticas) |
| BI / Power BI | `GET /api/v1/validaciones/export?format=csv&incluir_ia=true` |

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