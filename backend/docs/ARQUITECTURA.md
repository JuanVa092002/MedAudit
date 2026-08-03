# Arquitectura

La IPS compara **prefactura** vs **historia clínica**. El sistema unifica esos datos, calcula inconsistencias y las expone por API.

## Flujo

```text
CSV IPS ──POST /cargas──► ETL ──► BD (Postgres / SQLite)
                                      │
Dataset unificado (seed) ─────────────┘
                                      │
                    GET /validaciones (+ export con IA)
                                      │
                         Frontend / BI / ML
```

1. Carga CSV crudos (o seed del unificado si la BD está vacía).
2. ETL → mismo formato que `datos_unificados_validaciones.csv`.
3. Reglas + IA marcan alertas por línea.
4. API para dashboard, export y BI.

## Capas

| Capa | Dónde | Qué hace |
|------|-------|----------|
| HTTP | `app/api/v1/` | Rutas |
| Contratos | `app/schemas/` | JSON (Pydantic) |
| Negocio | `app/services/` | ETL, reglas, enriquecimiento |
| Persistencia | `app/models/` + `core/database.py` | Tablas |
| IA | `app/ml/` | Knowledge CIE-10/CUPS + pairwise CUPS |

La lógica de negocio no vive en los routers.

## Granularidad

| Concepto | Significado |
|----------|-------------|
| Línea | Una fila HC ± prefactura (lo que devuelve la API) |
| Atención | Agrupa por `id_atencion` (el frontend agrupa) |
| Carga | Un upload = un `carga_id` |

Contrato interactivo → http://localhost:8000/docs
