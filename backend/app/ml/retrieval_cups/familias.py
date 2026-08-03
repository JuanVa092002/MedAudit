"""Esquema formal de familias del dataset definitivo (Fase P8a).

Formaliza las familias de pares ``(texto_clinico, descripcion_cups)`` que el
generador definitivo produce, derivadas de la política conceptual de P7:

> Un cualificador adicional en el CUPS no constituye por sí solo un
> ``CODIGO_NO_COINCIDE`` si el texto clínico no lo contradice. Si el texto
> clínico especifica explícitamente un valor incompatible con el CUPS
> facturado, sí constituye ``CODIGO_NO_COINCIDE=1``.

Las familias se agrupan en MATCH (label=0), MISMATCH (label=1) y
ESPECIALES (etiqueta tentativa, NO mezclados en train/test hasta definir
política). El campo ``familia`` de cada par indica a cuál pertenece, para
auditoría y reporte por familia.
"""

from __future__ import annotations

from enum import Enum


class FamiliaMatch(str, Enum):
    """Familias de pares MATCH (``CODIGO_NO_COINCIDE = 0``)."""

    LEXICO = "match_lexico"                       # 1. texto ≈ desc CUPS (léxico)
    PARAFRASIS = "match_parafrasis"              # 2. paráfrasis (marco verbal)
    PARAFRASIS_CONTEXTO = "match_parafrasis_contexto"  # 3. + contexto irrelevante
    SUBSET = "match_subset"                      # 4. texto ⊂ desc CUPS (más corto)
    ATRIBUTO_NO_CONTRADICHO = "match_atributo_no_contradicado"  # 5. CUPS añade atributo, texto no lo menciona
    ATRIBUTO_COINCIDENTE = "match_atributo_coincidente"  # 6. ambos explicitan el mismo atributo


class FamiliaMismatch(str, Enum):
    """Familias de pares MISMATCH (``CODIGO_NO_COINCIDE = 1``)."""

    PROCEDIMIENTO_DIFERENTE = "mismatch_procedimiento_diferente"  # 1. soft (no relacionado)
    RELACIONADO_DIFERENTE = "mismatch_relacionado_diferente"     # 2. misma zona, proc. distinto
    HARD_MISMO_GRUPO = "mismatch_hard_mismo_grupo"               # 3. hard del mismo subgrupo
    ATRIBUTO_CONTRADICTORIO = "mismatch_atributo_contradictorio"  # 4. valor opuesto explícito
    COMBINADO_VS_SIMPLE = "mismatch_combinado_vs_simple"          # 5. combinado vs simple (servicio distinto)


class CasoEspecial(str, Enum):
    """Casos mantenidos separados (NO en train/test hasta definir etiqueta)."""

    DUPLICADO_CATALOGO = "duplicado_catalogo"        # misma desc, códigos distintos
    GRANULARIDAD_AMBIGUA = "granularidad_ambigua"     # subset sin contradicción (etiqueta tentativa 0)
    DIFERENCIA_RELEVANTE = "diferencia_relevante"     # dos valores opuestos (etiqueta tentativa 1)


# Etiquetas tentativas derivadas de la política conceptual P7 (no se mezclan
# en train/test; se reportan aparte para inspección).
ETIQUETA_TENTATIVA = {
    CasoEspecial.DUPLICADO_CATALOGO: 0,       # duplicado: mismo procedimiento → 0
    CasoEspecial.GRANULARIDAD_AMBIGUA: 0,     # no contradicción → 0
    CasoEspecial.DIFERENCIA_RELEVANTE: 1,    # contradicción explícita → 1
}


TODAS_FAMILIAS_MATCH = [f.value for f in FamiliaMatch]
TODAS_FAMILIAS_MISMATCH = [f.value for f in FamiliaMismatch]
TODOS_ESPECIALES = [c.value for c in CasoEspecial]
