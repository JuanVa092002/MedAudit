"""Adapter DL: RoBERTa español biomédico-clínico (familia MarIA / PlanTL).

Modelo: https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es

Nota: `PlanTL-GOB-ES/roberta-base-bne` está deprecado y ya no publica pesos
(solo README). Usamos el RoBERTa clínico de la misma familia, más adecuado
para textos de historia clínica / facturación médica.
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.ml.adapters.base_embeddings import ModeloDlEmbeddingsHf


class ModeloDlRobertaBiomedical(ModeloDlEmbeddingsHf):
    """Deep Learning: RoBERTa biomédico-clínico español (PlanTL / MarIA)."""

    nombre = "roberta-biomedical"
    version = "roberta-base-biomedical-clinical-es-v1"
    repo_id = "PlanTL-GOB-ES/roberta-base-biomedical-clinical-es"
    descripcion_corta = (
        "RoBERTa base biomédico-clínico español (MarIA/PlanTL). "
        "Sustituto práctico de roberta-base-bne (pesos retirados del Hub)."
    )

    def __init__(self, ruta_modelo: Path | None = None) -> None:
        super().__init__(Path(ruta_modelo or settings.dl_roberta_path))