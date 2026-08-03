# ML / DL

En runtime el backend **no entrena**: enriquece validaciones con reglas + knowledge + pairwise CUPS.

## Qué usa el producto

| Pieza | Rol |
|-------|-----|
| `knowledge.py` | `DIAGNOSTICO_NO_RELACIONADO` (CIE-10 ↔ CUPS) |
| `retrieval_cups/` | `CODIGO_NO_COINCIDE` (regla exacta + cross-encoder) |
| `service.py` | `enriquecer_registros_con_ia` (export / carga) |
| `rules.py` (services) | Flags estructurales |

Por fila: binarias 0/1, `alertas`, `severidad`, `justificacion`, `accion_recomendada`.  
`VALIDADO` = 0 si cualquier binaria está activa.

## Pesos (no van en Git)

```bash
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
uv run python -m app.ml.scripts.descargar_modelo_pairwise
```

Artefactos pairwise: `others/data/cups_retrieval/pairwise_definitivo/modelo/`.

## Scripts útiles

| Script | Uso |
|--------|-----|
| `descargar_modelo` / `descargar_modelo_pairwise` | Pesos |
| `verificar_setup` / `setup_equipo` | Onboarding |
| `entrenar_*` / `evaluar_*` (pairwise) | Offline, no runtime |
