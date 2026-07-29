# Inferencia Zero-Shot — Auditor Médico Digital

Sistema de clasificación **Zero-Shot** para inconsistencias semánticas clínicas
(diagnóstico CIE-10 vs procedimiento CUPS) antes de radicar la factura.

## Arquitectura (3 capas)

| Capa | Componente | Rol |
|------|------------|-----|
| 1 | `app/services/rules.py` | Reglas determinísticas: `CANTIDAD_DISCORDANTE`, `NO_FACTURADO`, `SIN_SOPORTE_CLINICO` (**no modificar**) |
| 2 | `app/ml/knowledge.py` + `app/ml/zeroshot_classifier.py` | Decisión primaria por **capa de conocimiento CIE-10/CUPS** (determinística, auditable); el coseno RoBERTa queda como **evidencia informativa** secundaria, no decide la clase |
| 3 | `app/services/explainer.py` | Plantillas determinísticas (sin LLM) |

### Modelo base

- Checkpoint local: `app/ml/models/roberta_base_biomedical_clinical_es/`
- Repo HF: [`PlanTL-GOB-ES/roberta-base-biomedical-clinical-es`](https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es)
- **Nota Capstone:** `PlanTL-GOB-ES/roberta-base-bne` está deprecado y ya no publica pesos.
  Usamos el RoBERTa clínico de la misma familia MarIA/PlanTL.

### Clases de salida (Capa 2)

| Clase | Cómo se decide |
|-------|----------------|
| `CODIGO_NO_COINCIDE` | Regla exacta `cups_hc != cups_facturado` (preferente; no usa DL) |
| `DIAGNOSTICO_NO_RELACIONADO` | Capa de conocimiento CIE-10/CUPS (`knowledge.evaluar_relacion`) → `NO_RELACIONADO` |
| `CONSISTENTE` | Capa de conocimiento → `RELACIONADO`, o `SIN_EVIDENCIA` (sin alerta) |
| `REQUIERE_REVISION` | Plantilla Capa 3 cuando la confianza es baja (<0.50) y la clase no es consistente |

El coseno RoBERTa queda como **score informativo** en el dict de salida (`scores`)
cuando no hay evidencia de conocimiento; **no decide la clase**. Semáforo:
`ROJO` (≥0.65), `AMARILLO` (≥0.50), `VERDE` (resto / consistente).

## Instalación / pesos

```bash
cd backend
uv sync
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
```

Dependencias ya declaradas en `pyproject.toml`: `torch`, `sentence-transformers`, `transformers`.

## API

### Inferencia por atención (flujo existente)

```bash
curl -X POST "http://localhost:8000/api/v1/inferencia/dl" \
  -H "Content-Type: application/json" \
  -d '{"id_atencion":"ATN-000005","modelo":"zeroshot-roberta"}'
```

### Inferencia semántica directa (demo Capstone / Streamlit)

```bash
curl -X POST "http://localhost:8000/api/v1/inferencia/semantica" \
  -H "Content-Type: application/json" \
  -d '{
    "diagnostico": "Infarto agudo del miocardio, no especificado",
    "procedimiento": "Angioplastia coronaria",
    "cups_hc": "391201",
    "cups_facturado": "391201"
  }'
```

Ejemplo con código discordante (regla exacta, sin depender del DL):

```bash
curl -X POST "http://localhost:8000/api/v1/inferencia/semantica" \
  -H "Content-Type: application/json" \
  -d '{
    "diagnostico": "Neumonia, no especificada",
    "procedimiento": "Radiografia de torax",
    "cups_hc": "871111",
    "cups_facturado": "881332"
  }'
```

### Estado / modelos

```bash
curl http://localhost:8000/api/v1/inferencia/status
curl http://localhost:8000/api/v1/modelos
```

El modelo activo por defecto es `zeroshot-roberta` si los pesos locales están disponibles.

## Tests

```bash
# Rápidos (regla CUPS + plantillas, sin cargar pesos)
uv run pytest tests/test_zeroshot_classifier.py -q -m "not slow"

# Incluye smoke con modelo real
uv run pytest tests/test_zeroshot_classifier.py -q
```

## Performance

- Carga del modelo: una sola vez (singleton `get_classifier()`).
- Inferencia CPU: objetivo &lt; 1 s por transacción tras el warm-up.
- Hipótesis NLI cacheadas en embeddings al cargar.

## Archivos clave

```text
app/ml/zeroshot_classifier.py
app/ml/adapters/zeroshot_roberta.py
app/services/explainer.py
app/api/v1/inferencia.py          # + POST /semantica
app/schemas/inferencia.py
app/ml/registry.py                # preferencia zeroshot-roberta
tests/test_zeroshot_classifier.py
```
