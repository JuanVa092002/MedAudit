# Resultados de evaluación DL

Aquí se guardan los reportes de:

```bash
uv run python -m app.ml.scripts.evaluar_modelos
```

Archivos típicos:

- `eval_YYYYMMDD_HHMMSS.json` — métricas completas
- `eval_YYYYMMDD_HHMMSS.md` — tabla comparativa

Los JSON grandes de corridas locales se ignoran en Git; el benchmark compartido del equipo está en `reference/`.
