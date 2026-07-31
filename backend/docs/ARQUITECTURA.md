# Arquitectura del sistema

Vista general para entender el flujo sin leer código.

## Problema que resuelve

La IPS necesita comprobar que lo facturado en la **prefactura** coincide con lo registrado en la **historia clínica** (HC). Hoy eso se hace manualmente y genera errores costosos.

El sistema:

1. Recibe archivos CSV de la IPS (o usa el dataset unificado ya procesado).
2. Unifica HC + prefactura + paciente + atención en un solo registro por línea.
3. Calcula banderas de inconsistencia (`NO_FACTURADO`, `CANTIDAD_DISCORDANTE`, etc.).
4. Expone todo vía API para dashboard, BI y modelos ML/DL.

## Diagrama de flujo

```text
┌─────────────────────────────────────────────────────────────────┐
│                         USUARIO IPS                              │
│              (cajera / auditor — no técnico)                     │
└───────────────┬─────────────────────────────┬───────────────────┘
                │ sube CSV                     │ consulta / corrige
                ▼                              ▼
┌───────────────────────┐          ┌─────────────────────────────┐
│   FRONTEND (futuro)   │◄────────►│      BACKEND FastAPI          │
│   Dashboard, upload   │   REST   │  app/                         │
└───────────────────────┘          │                               │
                                   │  api/v1/     → HTTP            │
                                   │  services/   → ETL, reglas     │
                                   │  ml/         → inferencia      │
                                   │  models/     → SQLite          │
                                   └───────────┬───────────────────┘
                                               │
                    ┌──────────────────────────┼──────────────────────────┐
                    ▼                          ▼                          ▼
           ┌──────────────┐          ┌─────────────────┐        ┌─────────────────┐
           │   SQLite     │          │  ML / DL        │        │  BI (Power BI,  │
           │ auditoria.db │          │  (adapters)     │        │  Looker, Excel) │
           └──────────────┘          └─────────────────┘        └─────────────────┘
```

## Flujo de datos

### Arranque (desarrollo / demo)

```text
others/data/datos_unificados_validaciones.csv
        │
        ▼  seed automático (si BD vacía)
   SQLite (validaciones)
        │
        ▼
   GET /api/v1/validaciones
```

### Carga nueva desde la IPS

```text
Cajera sube 4–5 CSV  →  POST /api/v1/cargas
        │
        ▼  BackgroundTasks
   ETL (app/services/etl.py)
        │
        ▼  mismo formato que datos_unificados_validaciones.csv
   SQLite (nueva carga activa)
        │
        ▼
   API lista para Frontend / BI / ML
```

## Capas del backend

| Capa | Carpeta | Responsabilidad |
|------|---------|-----------------|
| HTTP | `app/api/v1/` | Rutas, validación de request, códigos HTTP |
| Contratos | `app/schemas/` | Forma exacta del JSON (Pydantic) |
| Negocio | `app/services/` | ETL, reglas, consultas, resúmenes, plantillas de justificación |
| Persistencia | `app/models/` + `app/core/database.py` | Tablas SQLAlchemy |
| Conocimiento clínico | `app/ml/knowledge.py` | Relación CIE-10↔CUPS determinística (decide DIAGNOSTICO_NO_RELACIONADO) |
| ML / DL | `app/ml/` | Adapters DL (RoBERTa, BETO, DistilBERT…), codificación CUPS (TextCNN/BETO), enriquecimiento IA del export |

Regla: **la lógica de negocio no vive en los endpoints**. Los routers solo delegan a `services/`.

## Endpoints por actor

| Actor | Endpoints principales |
|-------|----------------------|
| Frontend dashboard | `GET /validaciones/resumen`, `GET /validaciones` |
| Frontend detalle | `GET /validaciones/{id}`, `PATCH /validaciones/{id}` |
| Frontend upload | `POST /cargas`, `GET /cargas/{id}` |
| Frontend auditoría IA | `POST /validaciones/{id}/auditar` |
| ML entrenamiento | `GET /validaciones/export?format=csv` |
| ML inferencia | `POST /inferencia/ml`, `POST /inferencia/dl` |
| BI | `GET /validaciones/export?format=csv` |
| Monitoreo | `GET /health`, `GET /api/v1/meta` |

Contrato completo e interactivo → http://localhost:8000/docs

## Granularidad de los datos

| Concepto | En el CSV / API |
|----------|-----------------|
| **Registro / línea** | Una fila = un detalle HC ± línea de prefactura |
| **Atención** | Agrupación por `id_atencion` (varias líneas) |
| **Carga** | Un upload IPS = un `carga_id` |

El mockup de Frontend puede mostrar por **atención**; la API devuelve por **línea**. El frontend agrupa con `id_atencion`.

## Persistencia local

| Ruta | Qué guarda |
|------|------------|
| `storage/auditoria.db` | Cargas, validaciones, predicciones |
| `storage/uploads/{carga_id}/` | CSV crudos subidos |

En producción (Render) el filesystem es efímero → migrar a Postgres u otro almacenamiento persistente.

## Integración ML/DL (sin romper la API)

```text
PuertoModeloDl (app/ml/port.py)
        ▲
        │ implementan
   adapters/ (RoBERTa, BETO, DistilBERT, BERT español, dummy_ml)
        ▲
        │ usa (registry + service)
   service.py  →  inferir_validacion() / inferir_semantica()
        ▲
        │ expone
   api/v1/inferencia.py  →  NO cambiar rutas al integrar modelo
```

### Enriquecimiento IA del export

El endpoint `GET /api/v1/validaciones/export` enriquece siempre cada fila con etiquetas
**multi-label** a partir de las 5 inconsistencias binarias (3 estructurales de `rules.py` +
2 semánticas: la capa de conocimiento `knowledge.py` para DIAGNOSTICO_NO_RELACIONADO y la
TextCNN de codificación —predict-and-compare— para CODIGO_NO_COINCIDE). La columna `alertas`
lista las etiquetas activas y `severidad` toma la más crítica (sin cargar el modelo RoBERTa
en este flujo, que es masivo). El compositor de justificación/acción
(`_componer_auditoria_multilabel`) describe las inconsistencias sin afirmación clínica absoluta.

### Capa de conocimiento determinística

`app/ml/knowledge.py` decide la relación diagnóstico CIE-10 ↔ procedimiento CUPS sin DL:
mapea capítulos CIE-10 y grupos CUPS a familias clínicas y emite `RELACIONADO` /
`NO_RELACIONADO` / `SIN_EVIDENCIA`. Es la fuente de `DIAGNOSTICO_NO_RELACIONADO` en el
enriquecimiento del export; el RoBERTa (coseno) queda solo como evidencia informativa en el
endpoint ad-hoc `/inferencia/semantica`.
