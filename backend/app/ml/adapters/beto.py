"""Adapter DL: BETO — BERT español (Whole Word Masking, uncased).

Modelo: https://huggingface.co/dccuchile/bert-base-spanish-wwm-uncased
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.ml.adapters.base_embeddings import ModeloDlEmbeddingsHf


class ModeloDlBeto(ModeloDlEmbeddingsHf):
    """Deep Learning: BETO (Spanish BERT) para similitud semántica HC vs prefactura."""

    nombre = "beto"
    version = "bert-base-spanish-wwm-uncased-v1"
    repo_id = "dccuchile/bert-base-spanish-wwm-uncased"
    descripcion_corta = (
        "BETO uncased (Spanish BERT, Whole Word Masking). "
        "Preentrenado en corpus español grande."
    )

    def __init__(self, ruta_modelo: Path | None = None) -> None:
        super().__init__(Path(ruta_modelo or settings.dl_beto_path))
