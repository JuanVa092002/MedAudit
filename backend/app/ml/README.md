# ML / DL

Inferencia y enriquecimiento de auditoría. El backend **no entrena** modelos en runtime;
solo consume adapters DL registrados + una capa de conocimiento determinística.

## Componentes

| Archivo | Rol |
|---------|-----|
| `port.py` | Contrato `PuertoModeloDl` que implementan los adapters DL |
| `service.py` | Orquestación: `inferir_validacion`, `inferir_semantica` y **enriquecimiento IA del export** (`enriquecer_registros_con_ia`) |
| `registry.py` | Registro de adapters DL disponibles |
| `knowledge.py` | **Capa de conocimiento CIE-10/CUPS** determinística (relación diagnóstico↔procedimiento) |
| `zeroshot_classifier.py` | Clasificador semántico: regla CUPS → capa de conocimiento → evidencia de coseno (RoBERTa biomédico) |
| `adapters/` | Implementaciones DL: `zeroshot_roberta`, `roberta_biomedical`, `beto`, `distilbert_multilingual`, `bert_espanol`, `dummy_ml` |
| `codificacion/` | TextCNN (Kim 2014) sobre embeddings BETO + BETO fine-tuned para codificación CUPS automática |
| `evaluation/` | Runner de evaluación de modelos |
| `metrics/` | Métricas de clasificación (binaria y multiclase) |
| `scripts/` | `descargar_modelo`, `evaluar_modelos`, `verificar_setup`, `setup_equipo` |

## Inferencia por validación (endpoints `/inferencia/*` y `/validaciones/{id}/auditar`)

```python
{
    "resultado": "CON_INCONSISTENCIAS" | "SIN_INCONSISTENCIAS",
    "resumen": "texto corto para la UI",
    "alertas": [...],
    "modelo_usado": "nombre-version",
}
```

Implementar el contrato `PuertoModeloDl` en `adapters/` y registrarlo en `registry.py` **sin
cambiar rutas** de `app/api/v1/inferencia.py`.

## Enriquecimiento IA del export (`/validaciones/export`)

El enriquecimiento IA se aplica **siempre** a cada export (CSV y JSON).

`ServicioModelos.enriquecer_registros_con_ia` añade por fila, en formato **multi-label**:

- `DIAGNOSTICO_NO_RELACIONADO` (0/1) — capa de conocimiento (`evaluar_relacion`)
- `CODIGO_NO_COINCIDE` (0/1) — dos capas:
  1. Regla exacta (determinística): `cups_hc != cups_facturado`.
  2. **Verificación DL (TextCNN de `codificacion/`, predict-and-compare)**: si la regla
     exacta no dispara, el modelo re-deriva el código CUPS esperado desde el texto
     clínico (`descripcion`) y lo compara con el facturado. Detecta facturación con
     código inconsistente aunque HC y prefactura traigan el mismo código. Sin
     artefactos entrenados se degrada a solo la regla exacta.
- `justificacion` — descripción de las inconsistencias activas (sin afirmar clínica)
- `accion_recomendada` — acción recomendada por inconsistencia
- `VALIDADO` — se reCalcula a 0 si **cualquiera** de las 5 binarias está activa

La capa de IA **no carga el RoBERTa** en este flujo: usa `knowledge.evaluar_relacion`
(determinística), la TextCNN de codificación (carga perezosa y cacheada) y
`_componer_auditoria_multilabel` (composición de texto), lo que hace el export masivo
rápido. El RoBERTa solo se carga vía el clasificador Zero-Shot del endpoint ad-hoc
`/inferencia/semantica`.

Lo trigacional de alertas/severidad (en `app/api/v1/validaciones.py`):

- `alertas` = etiquetas `CONSTANT_CASE` activas separadas por ` | `, o `CONSISTENTE`
- `severidad` = la más crítica (`ALTA` > `MEDIA`) o **vacía** si ninguna activa

## Tarea DL adicional: codificación clínica automática (`codificacion/`)

Clasificación supervisada texto libre → código (CUPS exacto, grupo CUPS o capítulo CIE-10).
Compara una **TextCNN** (CNN de texto con transfer learning sobre embeddings subword de BETO)
contra **BETO fine-tuned**.

```bash
uv run python -m app.ml.codificacion.entrenar --tarea grupo_cups
uv run python -m app.ml.codificacion.entrenar --tarea codigo_cups --split-por-texto   # sin fuga
```

- Artefactos: `models/codificacion/<tarea>/{textcnn,bert}/`
- Reportes: `results/eval_codificacion_*.json`
- API: `POST /api/v1/codificacion/predecir`
- **Honestidad**: el dataset es sintético (18 descripciones únicas); el split estándar
  mide memorización, `--split-por-texto` mide generalización real.

## Modelo base Zero-Shot

- Checkpoint local: `app/ml/models/roberta_base_biomedical_clinical_es/`
- Repo HF: [`PlanTL-GOB-ES/roberta-base-biomedical-clinical-es`](https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es)

```bash
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
```