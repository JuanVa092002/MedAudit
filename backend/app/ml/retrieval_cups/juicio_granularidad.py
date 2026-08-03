"""Regla de juicio del auditor sobre pares candidatos a granularidad (Fase P7c).

Regla determinista y trazable que clasifica un par de CUPS candidatos a
granularidad en:

- ``AMBIGUO``: la diferencia es administrativa o un cualificador añadido por
  el código más específico **sin contradecir** el texto general → no debería
  alertar (etiqueta tentativa 0).
- ``DIFERENCIA_RELEVANTE``: la diferencia son **dos valores opuestos** de la
  misma dimensión en descripciones distintas → el texto y el código se
  contradicen → debería alertar (etiqueta tentativa 1).
- ``DIFERENTE``: la diferencia incluye tokens clínicos que cambian la
  identidad del procedimiento (combinado, otro órgano, extensión) → debería
  alertar (etiqueta tentativa 1).
- ``DUPLICADO``: descripciones idénticas, códigos distintos (problema de
  calidad del catálogo) → etiqueta tentativa 0.
- ``FALSO_POSITIVO``: el detector marcó granularidad sin relación estructural
  real.

Reutilizada por el script de muestra (P7) y por el ensamblaje de casos
especiales del dataset definitivo (P8).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pares de valores opuestos de la misma dimensión (contradicción sólo si cada
# uno está en una descripción distinta).
OPUESTOS = [
    {"ANTERIOR", "POSTERIOR"},
    {"DERECHA", "IZQUIERDA"},
    {"BILATERAL", "UNILATERAL"},
    {"ABIERTA", "LAPAROSCOPICA"},
    {"ABIERTA", "ENDOSCOPICA"},
    {"ENDOSCOPICA", "LAPAROSCOPICA"},
    {"ENDOSCOPICA", "PERCUTANEA"},
    {"ENDOSCOPICA", "PERCUTANEO"},
    {"ABIERTA", "PERCUTANEA"},
    {"ABIERTA", "PERCUTANEO"},
    {"DIAGNOSTICA", "TERAPEUTICA"},
    {"DIAGNOSTICO", "TERAPEUTICO"},
    {"MANUAL", "ASISTIDA"},
]

ADMIN_TOKENS = {"SOD"}

# Tokens que indican que el procedimiento cambia de identidad.
CLINICAMENTE_DISTINTO = {
    "COMBINADA", "RETROESTERNAL", "CARPO", "METACARPO",
}

# Términos de granularidad (vía/abordaje/lateralidad/modalidad).
GRANULARIDAD = {
    "VIA": "via_quirurgica", "ABIERTA": "via_quirurgica", "ABIERTO": "via_quirurgica",
    "LAPAROSCOPICA": "via_quirurgica", "LAPAROSCOPICO": "via_quirurgica",
    "ENDOSCOPICA": "via_quirurgica", "ENDOSCOPICO": "via_quirurgica",
    "PERCUTANEA": "via_quirurgica", "PERCUTANEO": "via_quirurgica",
    "ROBOTICA": "via_quirurgica", "ASISTIDA": "via_quirurgica", "MANUAL": "via_quirurgica",
    "ANTERIOR": "abordaje", "POSTERIOR": "abordaje", "LATERAL": "abordaje",
    "MEDIAL": "abordaje", "TRANSORAL": "abordaje",
    "DERECHA": "lateralidad", "IZQUIERDA": "lateralidad",
    "BILATERAL": "lateralidad", "UNILATERAL": "lateralidad",
    "DIAGNOSTICA": "modalidad", "DIAGNOSTICO": "modalidad",
    "TERAPEUTICA": "modalidad", "TERAPEUTICO": "modalidad",
}


@dataclass(frozen=True)
class Juicio:
    juicio: str
    explicacion: str
    etiqueta_tentativa: int  # 0/1 tentativo según política conceptual P7


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", s.upper()))


def _es_opuestos(diff_a: set[str], diff_b: set[str]) -> bool:
    for par in OPUESTOS:
        x, y = tuple(par)
        if (x in diff_a and y in diff_b) or (y in diff_a and x in diff_b):
            return True
    return False


def juzgar_pare(desc_a: str, desc_b: str) -> Juicio:
    """Juzga un par de descripciones CUPS y devuelve el juicio + etiqueta
    tentativa según la política conceptual P7."""
    ta, tb = _tokens(desc_a), _tokens(desc_b)
    if ta == tb:
        return Juicio("DUPLICADO",
                      "Descripciones idénticas; códigos distintos (problema de calidad del catálogo).",
                      0)
    diff = ta ^ tb
    diff_a, diff_b = ta - tb, tb - ta
    granulares = {t for t in diff if t in GRANULARIDAD}
    no_granulares = diff - granulares
    if _es_opuestos(diff_a, diff_b):
        return Juicio("DIFERENCIA_RELEVANTE",
                      "Diferencia son dos valores opuestos de la misma dimensión (el texto y el código se contradicen).",
                      1)
    if diff and diff <= ADMIN_TOKENS:
        return Juicio("AMBIGUO", "Diferencia puramente administrativa (SOD); no cambia el procedimiento.", 0)
    if no_granulares == set() and granulares:
        return Juicio("AMBIGUO",
                      "El código más específico añade sólo un cualificador de granularidad sin contradecir el texto general.",
                      0)
    if no_granulares & CLINICAMENTE_DISTINTO:
        return Juicio("DIFERENTE",
                      "La diferencia incluye tokens clínicos que cambian la identidad del procedimiento (combinado/otro órgano/extensión).",
                      1)
    if no_granulares:
        return Juicio("AMBIGUO",
                      "Diferencia es sinonimia/especificidad menor sin cambiar el procedimiento base.", 0)
    return Juicio("AMBIGUO", "Diferencia es granularidad del catálogo sin contradicción clínica.", 0)
