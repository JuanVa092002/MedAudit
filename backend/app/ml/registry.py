"""Registro de modelos Deep Learning enchufables (solo Hugging Face).

Agrega un adapter nuevo aquí y automáticamente entra a:
- GET /api/v1/modelos
- Inferencia (si lo eliges como activo)
- Evaluación comparativa (scripts/evaluar_modelos.py)
"""

from __future__ import annotations

from app.ml.adapters.bert_espanol import ModeloDlBertEspanol
from app.ml.adapters.beto import ModeloDlBeto
from app.ml.adapters.distilbert_multilingual import ModeloDlDistilbertMultilingual
from app.ml.adapters.roberta_biomedical import ModeloDlRobertaBiomedical
from app.ml.adapters.zeroshot_roberta import ModeloDlZeroshotRoberta
from app.ml.port import PuertoModeloDl

# Orden de preferencia: Zero-Shot semántico primero
PREFERENCIA_MODELOS = (
    "zeroshot-roberta",
    "roberta-biomedical",
    "distilbert-multilingual",
    "beto",
    "bert-espanol",
)


def construir_registry() -> dict[str, PuertoModeloDl]:
    """
    Catálogo de modelos DL del proyecto.

    1. zeroshot-roberta       → RoBERTa clínico + NLI Zero-Shot (Capa 2 Capstone)
    2. roberta-biomedical     → embeddings coseno (PlanTL clínico)
    3. distilbert-multilingual
    4. beto
    5. bert-espanol
    """
    modelos = [
        ModeloDlZeroshotRoberta(),
        ModeloDlRobertaBiomedical(),
        ModeloDlDistilbertMultilingual(),
        ModeloDlBeto(),
        ModeloDlBertEspanol(),
    ]
    return {m.nombre: m for m in modelos}


def listar_disponibles(registry: dict[str, PuertoModeloDl] | None = None) -> list[PuertoModeloDl]:
    reg = registry or construir_registry()
    return [m for m in reg.values() if m.disponible]


def obtener_modelo(
    nombre: str | None = None,
    registry: dict[str, PuertoModeloDl] | None = None,
) -> PuertoModeloDl:
    """Devuelve un modelo por nombre, o el primero disponible según preferencia."""
    reg = registry or construir_registry()
    if nombre:
        if nombre not in reg:
            raise KeyError(f"Modelo '{nombre}' no está en el registry. Opciones: {list(reg)}")
        modelo = reg[nombre]
        if not modelo.disponible:
            raise RuntimeError(f"Modelo '{nombre}' registrado pero no disponible en disco.")
        return modelo

    for preferido in PREFERENCIA_MODELOS:
        if preferido in reg and reg[preferido].disponible:
            return reg[preferido]
    raise RuntimeError(
        "No hay ningún modelo DL disponible. "
        "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo --todos"
    )
