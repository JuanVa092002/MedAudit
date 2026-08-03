# ML / DL

Inferencia y enriquecimiento de auditoría. El backend **no entrena** modelos en runtime;
solo consume adapters DL registrados + una capa de conocimiento determinística.

## Componentes

| Archivo | Rol |
|---------|-----|
| `port.py` | Contrato `PuertoModeloDl` que implementan los adapters DL |
| `service.py` | **Enriquecimiento IA del export** (`enriquecer_registros_con_ia`) + `status()` |
| `registry.py` | Registro de adapters DL disponibles |
| `knowledge.py` | **Capa de conocimiento CIE-10/CUPS** determinística (relación diagnóstico↔procedimiento) |
| `zeroshot_classifier.py` | Clasificador semántico: regla CUPS → capa de conocimiento → evidencia de coseno (RoBERTa biomédico) |
| `adapters/` | Implementaciones DL: `zeroshot_roberta`, `roberta_biomedical`, `beto`, `distilbert_multilingual`, `bert_espanol`, `dummy_ml` |
| `retrieval_cups/` | Cross-encoder pairwise (RoBERTa biomedical-clinical-es) para `CODIGO_NO_COINCIDE` + compositor (reglas de atributos) |
| `evaluation/` | Runner de evaluación de modelos |
| `metrics/` | Métricas de clasificación (binaria y multiclase) |
| `scripts/` | `descargar_modelo`, `evaluar_modelos`, `verificar_setup`, `setup_equipo` |

## Enriquecimiento IA del export (`/validaciones/export`)

El enriquecimiento IA se aplica **siempre** a cada export (CSV y JSON).

`ServicioModelos.enriquecer_registros_con_ia` añade por fila, en formato **multi-label**:

- `DIAGNOSTICO_NO_RELACIONADO` (0/1) — capa de conocimiento (`evaluar_relacion`)
- `CODIGO_NO_COINCIDE` (0/1) — dos capas:
  1. Regla exacta (determinística): `cups_hc != cups_facturado`.
  2. **Cross-encoder pairwise (`retrieval_cups/compositor.py`)**: si la regla
     exacta no dispara, el compositor compara semánticamente el texto clínico
     (`descripcion`) con la descripción oficial del CUPS facturado usando un
     RoBERTa biomedical-clinical-es fine-tuneado como cross-encoder, y aplica la
     política de atributos explícitos (vía/abordaje/lateralidad/modalidad).
     Detecta facturación con código inconsistente aunque HC y prefactura traigan
     el mismo código. Si los artefactos del modelo no están descargados (ver
     `scripts/descargar_modelo_pairwise`) se degrada silenciosamente a solo la
     regla exacta.
- `justificacion` — descripción de las inconsistencias activas (sin afirmar clínica)
- `accion_recomendada` — acción recomendada por inconsistencia
- `VALIDADO` — se reCalcula a 0 si **cualquiera** de las 5 binarias está activa

La capa de IA **no carga el RoBERTa zero-shot** en este flujo: usa `knowledge.evaluar_relacion`
(determinística), el cross-encoder pairwise de `retrieval_cups/` (carga perezosa y
cacheada) y `_componer_auditoria_multilabel` (composición de texto), lo que hace el
export masivo rápido.

Lo trigacional de alertas/severidad (en `app/api/v1/validaciones.py`):

- `alertas` = etiquetas `CONSTANT_CASE` activas separadas por ` | `, o `CONSISTENTE`
- `severidad` = la más crítica (`ALTA` > `MEDIA`) o **vacía** si ninguna activa

## Tarea DL: `CODIGO_NO_COINCIDE` (`retrieval_cups/`)

Cross-encoder pairwise `(texto_clínico, descripción_CUPS_normalizada) → 0/1` sobre
`roberta-base-biomedical-clinical-es`, combinado con una política determinística de
atributos explícitos (vía/abordaje/lateralidad/modalidad) en el `compositor`.

- Dataset: sintético sobre catálogo CUPS 2026 (familias MATCH/MISMATCH), split por
  CUPS sin fuga + set adversarial separado.
- Artefactos: `others/data/cups_retrieval/pairwise_definitivo/modelo/` (se descargan
  vía `scripts/descargar_modelo_pairwise` desde Google Drive; no se commitean en Git).
- Uso en producto: verificación `CODIGO_NO_COINCIDE` en el export (via `compositor.decidir`).

## Modelo base Zero-Shot

- Checkpoint local: `app/ml/models/roberta_base_biomedical_clinical_es/`
- Repo HF: [`PlanTL-GOB-ES/roberta-base-biomedical-clinical-es`](https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es)

```bash
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
```