"""Descarga los modelos Deep Learning de Hugging Face al proyecto.

Ejemplos:
  uv run python -m app.ml.scripts.descargar_modelo --todos
  uv run python -m app.ml.scripts.descargar_modelo --modelo bert-espanol
  uv run python -m app.ml.scripts.descargar_modelo --modelo beto
  uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical
  uv run python -m app.ml.scripts.descargar_modelo --modelo distilbert-multilingual
"""

from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

RAIZ_ML = Path(__file__).resolve().parent.parent
MODELOS = {
    "bert-espanol": {
        "repo_id": "hiiamsid/sentence_similarity_spanish_es",
        "local_dir": RAIZ_ML / "models" / "sentence_similarity_spanish_es",
    },
    "beto": {
        "repo_id": "dccuchile/bert-base-spanish-wwm-uncased",
        "local_dir": RAIZ_ML / "models" / "bert_base_spanish_wwm_uncased",
    },
    "roberta-biomedical": {
        "repo_id": "PlanTL-GOB-ES/roberta-base-biomedical-clinical-es",
        "local_dir": RAIZ_ML / "models" / "roberta_base_biomedical_clinical_es",
    },
    "distilbert-multilingual": {
        "repo_id": "distilbert/distilbert-base-multilingual-cased",
        "local_dir": RAIZ_ML / "models" / "distilbert_base_multilingual_cased",
    },
}


def descargar(nombre: str) -> Path:
    if nombre not in MODELOS:
        raise KeyError(f"Modelo desconocido: {nombre}. Opciones: {list(MODELOS)}")
    meta = MODELOS[nombre]
    destino: Path = meta["local_dir"]
    destino.mkdir(parents=True, exist_ok=True)
    print(f"Descargando {meta['repo_id']} -> {destino}")
    ruta = snapshot_download(repo_id=meta["repo_id"], local_dir=str(destino))
    print(f"Listo: {ruta}")
    return Path(ruta)


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga modelos HF del auditor DL")
    parser.add_argument(
        "--modelo",
        choices=list(MODELOS),
        default=None,
        help="Un modelo concreto",
    )
    parser.add_argument(
        "--todos",
        action="store_true",
        help="Descarga los 4 modelos HF del proyecto",
    )
    args = parser.parse_args()

    if args.todos or args.modelo is None:
        for nombre in MODELOS:
            descargar(nombre)
    else:
        descargar(args.modelo)


if __name__ == "__main__":
    main()
