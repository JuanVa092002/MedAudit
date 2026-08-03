"""Componente DL de `CODIGO_NO_COINCIDE` vía retrieval sobre el catálogo CUPS 2026.

Arquitectura objetivo (la salida del componente es estrictamente binaria
`CODIGO_NO_COINCIDE ∈ {0,1}`; el Top-K y la confianza son internos)::

    descripción clínica
          ↓
    encoder biomédico español
          ↓
    embedding de la query
          ↓
    similarity search contra catálogo CUPS 2026 (docs pre-embebidos)
          ↓
    Top-K CUPS candidatos
          ↓
    (opcional) cross-encoder reranking
          ↓
    CUPS esperado
          ↓
    comparar con CUPS facturado
          ↓
    CODIGO_NO_COINCIDE = 0/1

Este módulo cubre **solo la construcción del dataset** (Fases 0–4 del plan):
catálogo CUPS, plantillas de estilo desde CodiESP-P/MedProcNER, generación
sintética anclada a CUPS con hard/soft negatives, split grouped por CUPS y
benchmarks seen/unseen-CUPS. El modelo de retrieval (Fases 5–7) se diseña
tras medir el dataset; el pipeline es **encoder-agnostic** y
**generator-agnostic** (generador determinista por defecto, LLM enchufable).

El módulo ``app.ml.codificacion`` (TextCNN + BETO) se conserva intacto como
baseline documentado: su F1=1.0 sobre el dataset histórico se interpreta como
memorización de un mapeo texto→código ficticio (8/18 códigos no existen en el
catálogo CUPS 2026 real; 10/18 existen con descripción distinta), no como
evidencia de capacidad de codificación clínica.
"""

from __future__ import annotations

from app.ml.retrieval_cups.catalogo import (
    CatalogoCups,
    CodigoCups,
    cargar_catalogo,
    documento_retrieval,
    guardar_catalogo,
    limpiar_catalogo,
)
from app.ml.retrieval_cups.estilo import (
    DIR_CORPUS_DEFAULT,
    PlantillaEstilo,
    construir_o_cargar,
    descargar_corpus,
)
from app.ml.retrieval_cups.generacion import (
    EjemploContrastivo,
    EjemploRetrieval,
    Generador,
    GeneradorDeterminista,
    GeneradorLLM,
    generar_dataset,
    generar_para_cups,
    generar_sanity,
    guardar_jsonl,
)
from app.ml.retrieval_cups.negatives import (
    Negativos,
    negativos_para_retrieval,
    seleccionar_negativos,
)
from app.ml.retrieval_cups.split import (
    AuditoriaHonestidad,
    IndicesSplit,
    auditar,
    dedup_semantico_cross_split,
    marcar_cups_visto_en_train,
    particionar_por_cups,
)
from app.ml.retrieval_cups.adversarial import construir_adversarial
from app.ml.retrieval_cups.atributos import (
    Atributo,
    Dimension,
    atributo_para_contradecir,
    base_sin_atributos,
    extraer_atributos,
    valor_opuesto,
)
from app.ml.retrieval_cups.auditoria_granularidad import (
    encontrar_pares_granularidad,
    es_granularidad_de_enfoque,
    informe_granularidad,
)
from app.ml.retrieval_cups.compositor import Decision, decidir
from app.ml.retrieval_cups.dataset_definitivo import construir_dataset_definitivo
from app.ml.retrieval_cups.familias import (
    CasoEspecial,
    FamiliaMatch,
    FamiliaMismatch,
    TODAS_FAMILIAS_MISMATCH,
    TODAS_FAMILIAS_MATCH,
    TODOS_ESPECIALES,
)
from app.ml.retrieval_cups.juicio_granularidad import Juicio, juzgar_pare
from app.ml.retrieval_cups.pairwise import (
    EjemploPairwise,
    MetricasPairwise,
    SplitPairwise,
    cargar_jsonl_pares,
    construir_clasificador,
    construir_pares,
    construir_pares_v2,
    construir_pares_v3,
    entrenar_clasificador,
    evaluar_clasificador,
    falsos,
    guardar_jsonl_pares,
    particionar_por_codigo,
)

__all__ = [
    # Catálogo (Fase 0)
    "CatalogoCups",
    "CodigoCups",
    "cargar_catalogo",
    "limpiar_catalogo",
    "guardar_catalogo",
    "documento_retrieval",
    # Estilo (Fase 1)
    "PlantillaEstilo",
    "DIR_CORPUS_DEFAULT",
    "construir_o_cargar",
    "descargar_corpus",
    # Generación + negatives (Fase 2)
    "EjemploRetrieval",
    "EjemploContrastivo",
    "Generador",
    "GeneradorDeterminista",
    "GeneradorLLM",
    "Negativos",
    "seleccionar_negativos",
    "negativos_para_retrieval",
    "generar_dataset",
    "generar_para_cups",
    "generar_sanity",
    "guardar_jsonl",
    # Split (Fase 3)
    "IndicesSplit",
    "AuditoriaHonestidad",
    "particionar_por_cups",
    "dedup_semantico_cross_split",
    "marcar_cups_visto_en_train",
    "auditar",
    # Pairwise (Fase P) — clasificador binario CODIGO_NO_COINCIDE
    "EjemploPairwise",
    "MetricasPairwise",
    "SplitPairwise",
    "cargar_jsonl_pares",
    "construir_adversarial",
    "construir_clasificador",
    "construir_pares",
    "construir_pares_v2",
    "construir_pares_v3",
    "construir_dataset_definitivo",
    "entrenar_clasificador",
    "evaluar_clasificador",
    "falsos",
    "guardar_jsonl_pares",
    "particionar_por_codigo",
    # Atributos + política (Fase P8)
    "Atributo",
    "Dimension",
    "atributo_para_contradecir",
    "base_sin_atributos",
    "extraer_atributos",
    "valor_opuesto",
    # Familias (Fase P8)
    "CasoEspecial",
    "FamiliaMatch",
    "FamiliaMismatch",
    "TODAS_FAMILIAS_MISMATCH",
    "TODAS_FAMILIAS_MATCH",
    "TODOS_ESPECIALES",
    # Juicio de granularidad (Fase P7)
    "Juicio",
    "juzgar_pare",
    # Auditoría de granularidad (Fase P6)
    "encontrar_pares_granularidad",
    "es_granularidad_de_enfoque",
    "informe_granularidad",
    # Compositor (Fase P8g)
    "Decision",
    "decidir",
]
