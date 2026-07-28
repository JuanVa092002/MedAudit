"""Adapter DL: DistilBERT multilingual (Hugging Face).

Modelo: https://huggingface.co/distilbert/distilbert-base-multilingual-cased
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.ml.adapters.base_embeddings import ModeloDlEmbeddingsHf


class ModeloDlDistilbertMultilingual(ModeloDlEmbeddingsHf):
    """Deep Learning: DistilBERT multilingüe (incluye español) para similitud semántica."""

    nombre = "distilbert-multilingual"
    version = "distilbert-multilingual-cased-v1"
    repo_id = "distilbert/distilbert-base-multilingual-cased"
    descripcion_corta = "DistilBERT multilingual cased (104 idiomas)."

    def __init__(self, ruta_modelo: Path | None = None) -> None:
        super().__init__(Path(ruta_modelo or settings.dl_distilbert_path))
