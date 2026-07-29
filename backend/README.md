# Auditor Médico API — Backend MVP

Backend FastAPI para el capstone **Auditor Médico Basado en IA**.

> **Principio del MVP:** no limitar a Frontend, ML/DL ni herramientas BI.
> Se expone el dataset unificado completo (misma forma que `others/data/datos_unificados_validaciones.csv`).
> Después de la daily del equipo se pueden acotar campos; por ahora todo está disponible.

Documentación del proyecto → [`../README.md`](../README.md) y [`docs/`](docs/)  
**Setup equipo** → [`../EMPEZA_AQUI.md`](../EMPEZA_AQUI.md)  
Mapa del código backend → [`STRUCTURE.md`](STRUCTURE.md)

## Setup automático (recomendado)

```bash
cd backend
bash scripts/setup.sh          # Linux / WSL / Git Bash
# Windows PowerShell:
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

Verificación: `uv run python -m app.ml.scripts.verificar_setup`

## Datos del proyecto

| Qué | Dónde | Para qué |
|-----|-------|----------|
| **Dataset oficial** | `others/data/datos_unificados_validaciones.csv` | Seed al arrancar, estructura de la API, BI y ML |
| **Referencia de carga IPS** | `others/data_entregada_IPS/*.csv` | Solo ver qué columnas traen los CSV que sube la cajera — **no es data del sistema** |

El backend **no** usa `data_entregada_IPS` como fuente de datos. Solo carga `datos_unificados_validaciones.csv` al iniciar.

## Requisitos

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)

## Inicio rápido

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

| Recurso | URL |
|---------|-----|
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| Health | http://localhost:8000/health |

Al arrancar, si la base está vacía, se carga automáticamente `others/data/datos_unificados_validaciones.csv`.

---

## Quién consume qué

### Frontend Engineer (UI / dashboard app)

| Necesidad | Endpoint |
|-----------|----------|
| KPIs dashboard | `GET /api/v1/validaciones/resumen` |
| Tabla / filtros / detalle | `GET /api/v1/validaciones`, `/{id}` |
| Catálogo de campos | `GET /api/v1/validaciones/schema` |
| Corregir | `PATCH /api/v1/validaciones/{id}` |
| Analizar | `POST /api/v1/validaciones/{id}/auditar` o `/inferencia/*` |
| Subir data IPS | `POST /api/v1/cargas` |
| OpenAPI | http://localhost:8000/docs |

CORS abierto a `localhost:3000`, `5173`, `8080`. Pueden agrupar por `id_atencion` en cliente; el backend no impone una sola vista.

### ML / DL Engineer

| Necesidad | Endpoint / archivo |
|-----------|-------------------|
| Dataset completo para entrenar | `GET /api/v1/validaciones/export?format=csv` o `format=json` |
| Dataset **etiquetado con IA** (multi-label) | `GET /api/v1/validaciones/export?format=csv&incluir_ia=true` |
| Labels multi-label (0/1) | `CANTIDAD_DISCORDANTE`, `NO_FACTURADO`, `SIN_SOPORTE_CLINICO`, `DIAGNOSTICO_NO_RELACIONADO`, `CODIGO_NO_COINCIDE` |
| Resumen por fila | `alertas` (etiquetas activas separadas por ` \| ` o `CONSISTENTE`), `severidad` (la más crítica o vacía) |
| Features tabulares + texto | todo el registro unificado (CIE-10, CUPS, cantidades, descripciones…) |
| Codificación CUPS automática (capstone DL) | `POST /api/v1/codificacion/predecir` |
| Contrato de predicción | `POST /api/v1/inferencia/ml` y `/dl` |
| Reemplazar dummy ML | `app/ml/adapters/dummy_ml.py` vía `PuertoModeloDl` (`app/ml/port.py`) |

No hace falta pedir “campos permitidos”: exporten todo y seleccionen features en su notebook.

### Data / BI (Power BI, Looker Studio, Data Studio, Excel)

| Necesidad | Cómo |
|-----------|------|
| Conectar dataset | `GET http://localhost:8000/api/v1/validaciones/export?format=csv` |
| JSON masivo | `.../export?format=json` |
| Filtrar antes de exportar | mismos query params que `/validaciones` (`alerta=`, `eps=`, etc.) |
| KPIs preagregados | `GET /api/v1/validaciones/resumen` |

En Power BI / Looker: **Obtener datos → Web / CSV desde URL**.

### Data Engineer

| Necesidad | Endpoint |
|-----------|----------|
| Subir crudo IPS | `POST /api/v1/cargas` |
| Estado ETL | `GET /api/v1/cargas/{id}` |
| Mejorar transformación | `app/services/etl.py` |

### Cybersecurity / PM

| Necesidad | Dónde |
|-----------|-------|
| Inventario API | `/docs`, `/api/v1/meta`, `/health` |
| Auth (fase 2) | hooks listos; MVP sin JWT |

---

## Endpoints principales

### Salud

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado de la API |
| GET | `/api/v1/meta` | Versión, carga activa, modelos |

### Cargas (IPS → ETL automático)

| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/cargas` | Subir CSV crudos (multipart) |
| GET | `/api/v1/cargas` | Historial de cargas |
| GET | `/api/v1/cargas/{carga_id}` | Estado de una carga |
| GET | `/api/v1/cargas/{carga_id}/errores` | Errores legibles |

**Archivos requeridos en `POST /cargas`:**

- `pacientes.csv`
- `atenciones.csv`
- `historia_clinica.csv`
- `prefactura.csv`
- `cruce_validacion.csv` (opcional)

### Validaciones (data completa — no limitada)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/validaciones` | Lista paginada, **todos** los campos del unificado |
| GET | `/api/v1/validaciones/resumen` | KPIs (líneas, atenciones, alertas, severidad, EPS) |
| GET | `/api/v1/validaciones/schema` | Catálogo de campos |
| GET | `/api/v1/validaciones/export` | Dump CSV/JSON para BI y ML (`incluir_ia=true` añade etiquetas IA por fila) |
| GET | `/api/v1/validaciones/{id}` | Detalle (`id` numérico o `id_detalle`) |
| PATCH | `/api/v1/validaciones/{id}` | Corregir campos |
| POST | `/api/v1/validaciones/{id}/revalidar` | Recalcular flags |
| POST | `/api/v1/validaciones/{id}/auditar` | Auditar con ML+DL |

### Inferencia semántica y codificación

| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/inferencia/ml` | Inferencia ML |
| POST | `/api/v1/inferencia/dl` | Inferencia DL |
| POST | `/api/v1/inferencia/semantica` | Clasificación semántica diagnóstico↔procedimiento |
| POST | `/api/v1/inferencia` | Ambos modelos |
| POST | `/api/v1/codificacion/predecir` | Codificación CUPS automática (TextCNN/BETO) |
| GET | `/api/v1/inferencia/status` | Estado de modelos |
| GET | `/api/v1/modelos` | Versiones registradas |

Cada ítem trae la misma estructura que `others/data/datos_unificados_validaciones.csv` más:

- `id`, `carga_id`, `nota_auditor`
- flags anidados (`flags`) y estilo CSV (`CANTIDAD_DISCORDANTE`, …)
- `alerta_principal` y `severidad` derivados

**Filtros (válidos también en `/export`):**

```http
?page=1&page_size=200
&id_atencion=ATN-000005
&inconsistencia=SI
&alerta=NO_FACTURADO
&severidad=ALTA
&eps=Nueva EPS
&no_facturado=true
&cantidad_discordante=true
&validado=false
```

`page_size` hasta **1000**. Para dataset completo usar `/export`.

### Inferencia

| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/inferencia/ml` | Inferencia ML |
| POST | `/api/v1/inferencia/dl` | Inferencia DL |
| POST | `/api/v1/inferencia` | Ambos modelos |
| GET | `/api/v1/inferencia/status` | Estado de modelos |
| GET | `/api/v1/modelos` | Versiones registradas |

---

## Ejemplos

### Export BI / ML

```bash
# CSV (Power BI, Looker, Excel, pandas)
curl -o validaciones.csv "http://localhost:8000/api/v1/validaciones/export?format=csv"

# JSON completo
curl -o validaciones.json "http://localhost:8000/api/v1/validaciones/export?format=json"

# CSV etiquetado con IA (multi-label por fila + justificación + acción)
curl -o validaciones_con_ia.csv "http://localhost:8000/api/v1/validaciones/export?format=csv&incluir_ia=true"
```

Con `incluir_ia=true` cada fila se enriquece con (ver `STRUCTURE.md` y `app/ml/README.md`):

- (**Mayúsculas, 0/1**) `DIAGNOSTICO_NO_RELACIONADO`, `CODIGO_NO_COINCIDE` — capa de conocimiento CIE-10/CUPS
- `VALIDADO` se reCalcula a 0 si **cualquiera** de las 5 binarias está activa
- `alertas` — etiquetas `CONSTANT_CASE` activas separadas por ` | ` o `CONSISTENTE`
- `severidad` — la más crítica (`ALTA` > `MEDIA`) o **vacía** si ninguna activa
- `justificacion` — descripción de las inconsistencias activas (sin afirmación clínica absoluta)
- `accion_recomendada` — acción recomendada por inconsistencia activa

El enriquecimiento usa la **capa de conocimiento determinística** (`app/ml/knowledge.py`) y
un compositor de texto, por lo que no carga el RoBERTa en este flujo (masivo y rápido).

### Subir data IPS (prueba de ETL)

Los archivos deben tener las columnas documentadas en `others/data_entregada_IPS/` (solo referencia de estructura).
En este ejemplo se usan esos CSV de muestra para probar el endpoint:

```bash
curl -X POST http://localhost:8000/api/v1/cargas \
  -F "pacientes=@../others/data_entregada_IPS/01_pacientes.csv;filename=pacientes.csv" \
  -F "atenciones=@../others/data_entregada_IPS/02_atenciones.csv;filename=atenciones.csv" \
  -F "historia_clinica=@../others/data_entregada_IPS/03_historia_clinica_detalle.csv;filename=historia_clinica.csv" \
  -F "prefactura=@../others/data_entregada_IPS/04_prefactura.csv;filename=prefactura.csv"
```

El ETL convierte esa carga al mismo formato que `others/data/datos_unificados_validaciones.csv`.

### Inferencia

```bash
curl -X POST http://localhost:8000/api/v1/inferencia/ml \
  -H "Content-Type: application/json" \
  -d '{"id_atencion": "ATN-000005"}'
```

## Integración ML/DL

Los adapters DL implementan `PuertoModeloDl` (`app/ml/port.py`) y se registran en
`app/ml/registry.py`:

- `app/ml/adapters/dummy_ml.py` → modelo ML de prueba (reemplazar por el real)
- adapters DL RoBERTa/BETO/DistilBERT/BERT → ya conectados al endpoint `/inferencia/dl`

La **inferencia semántica** (diagnóstico↔procedimiento) vive en `app/ml/zeroshot_classifier.py`
+ `app/ml/knowledge.py` (capa de conocimiento determinística) y se expone en
`/inferencia/semantica` y `/validaciones/{id}/auditar`.

La **codificación CUPS automática** (capstone DL, TextCNN vs BETO) vive en
`app/ml/codificacion/` y se expone en `POST /codificacion/predecir`.

Ver también: [`app/ml/README.md`](app/ml/README.md).

## Tests

```bash
uv run pytest             # unit + smoke (sin cargar el modelo RoBERTa)
```

### Test E2E por shell (carga 4 CSV → ETL → export con IA)

```bash
./scripts/test_e2e_carga.sh
```

Genera los 4 CSV crudos (sin etiquetas) desde el dataset unificado, arranca una API sobre
BD temporal (sin seed), sube los CSV, espera el ETL, exporta con `incluir_ia=true` y valida
el contrato: columnas requeridas, orden contractual, las 5 binarias en 0/1, `alertas`,
`severidad`, `justificacion`/`accion_recomendada` coherentes, y `VALIDADO` consistente con
las 5 binarias. El CSV resultante se preserva en `storage/e2e_output/` para análisis.
