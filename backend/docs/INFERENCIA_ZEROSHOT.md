# Detección de inconsistencias (IA)

No hay endpoint de inferencia suelto: la IA corre en el **enriquecimiento del export / carga** (`enriquecer_registros_con_ia`).

## Capas

| Orden | Componente | Decide |
|-------|------------|--------|
| 1 | `app/services/rules.py` | `CANTIDAD_DISCORDANTE`, `NO_FACTURADO`, `SIN_SOPORTE_CLINICO` |
| 2 | `app/ml/knowledge.py` | `DIAGNOSTICO_NO_RELACIONADO` (CIE-10 ↔ CUPS, determinístico) |
| 3 | `app/ml/retrieval_cups/` | `CODIGO_NO_COINCIDE` (regla exacta + cross-encoder pairwise) |

Salida de negocio: `alertas`, `severidad`, `justificacion`, `accion_recomendada`.

El RoBERTa zero-shot (`zeroshot_classifier`) queda para evaluación/scripts; **no** decide en el export masivo.

## Pesos

```bash
cd backend
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
# Pairwise CUPS (producto):
uv run python -m app.ml.scripts.descargar_modelo_pairwise
```

Sin artefactos pairwise, `CODIGO_NO_COINCIDE` usa solo la regla exacta (`cups_hc != cups_facturado`).

Más detalle → [`../app/ml/README.md`](../app/ml/README.md)
