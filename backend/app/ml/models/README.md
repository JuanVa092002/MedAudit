# Modelos Deep Learning (pesos locales)

Los archivos grandes (`.safetensors`, `.bin`) **no se suben a Git**.
Se descargan en esta carpeta.

## Modelos del proyecto (4 Hugging Face)

| ID registry | Repo HF | Carpeta local |
|-------------|---------|---------------|
| `bert-espanol` | [`hiiamsid/sentence_similarity_spanish_es`](https://huggingface.co/hiiamsid/sentence_similarity_spanish_es) | `sentence_similarity_spanish_es/` |
| `beto` | [`dccuchile/bert-base-spanish-wwm-uncased`](https://huggingface.co/dccuchile/bert-base-spanish-wwm-uncased) | `bert_base_spanish_wwm_uncased/` |
| `roberta-biomedical` | [`PlanTL-GOB-ES/roberta-base-biomedical-clinical-es`](https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es) | `roberta_base_biomedical_clinical_es/` |
| `distilbert-multilingual` | [`distilbert/distilbert-base-multilingual-cased`](https://huggingface.co/distilbert/distilbert-base-multilingual-cased) | `distilbert_base_multilingual_cased/` |

> `PlanTL-GOB-ES/roberta-base-bne` ya no tiene pesos en Hugging Face (card deprecada).
> El registro usa el RoBERTa biomédico-clínico de PlanTL/MarIA.

## Cómo descargar

```bash
cd backend
uv sync
uv run python -m app.ml.scripts.descargar_modelo --todos
```

O uno por uno:

```bash
uv run python -m app.ml.scripts.descargar_modelo --modelo bert-espanol
uv run python -m app.ml.scripts.descargar_modelo --modelo beto
uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
uv run python -m app.ml.scripts.descargar_modelo --modelo distilbert-multilingual
```

## Comparar

```bash
uv run python -m app.ml.scripts.evaluar_modelos --modelos bert-espanol,beto,roberta-biomedical,distilbert-multilingual --limit 100 --rank f1
```
