# Modelos (pesos locales)

Los `.safetensors` / `.bin` **no van en Git** (~GB).

```bash
cd backend
uv run python -m app.ml.scripts.descargar_modelo --todos
# Pairwise de producto:
uv run python -m app.ml.scripts.descargar_modelo_pairwise
```

| ID | Repo HF |
|----|---------|
| `roberta-biomedical` | PlanTL-GOB-ES/roberta-base-biomedical-clinical-es |
| `bert-espanol` | hiiamsid/sentence_similarity_spanish_es |
| `beto` | dccuchile/bert-base-spanish-wwm-uncased |
| `distilbert-multilingual` | distilbert/distilbert-base-multilingual-cased |
