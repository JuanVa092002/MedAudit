"""Auditoría cuantitativa de granularidad ambigua del catálogo CUPS 2026 (Fase P6a).

Encuentra **candidatos** a granularidad ambigua: pares de códigos cuyas
descripciones representan el mismo procedimiento base y difieren sólo en un
cualificador de granularidad (vía/enfoque quirúrgica, abordaje, lateralidad,
modalidad), o donde una descripción es un subtipo/general de la otra.

**Importante:** esto produce *candidatos para inspección*, no una verdad
absoluta. No se asume que cualquier aparición de un término (p.ej. "VIA",
"ABIERTA") implica granularidad: se exige que las dos descripciones
compartan el mismo procedimiento base (la descripción con los términos de
granularidad retirados) y que la diferencia sea **sólo** términos de
granularidad. Si la diferencia incluye tokens no-granularidad (términos
clínicos que cambian el procedimiento), el par **no** se cuenta.

Categorías de granularidad (por patrón):

- ``via_quirurgica``: VIA, ABIERTA, LAPAROSCOPICA, ENDOSCOPICA,
  PERCUTANEA, ROBOTICA, CONVENCIONAL, etc.
- ``abordaje``: ANTERIOR, POSTERIOR, LATERAL, TRANSCANAL, TRANSVAGINAL,
  RETROPERITONEAL, SUBXIFOIDEA, etc.
- ``lateralidad``: DERECHA, IZQUIERDA, BILATERAL, UNILATERAL.
- ``modalidad``: DIAGNOSTICA, TERAPEUTICA.
- ``subtipo_general``: una descripción es subconjunto (subtipo más específico
  o general) de la otra — p.ej. "HISTERORRAFIA" vs "HISTERORRAFIA POR
  LAPAROTOMIA".
- ``otro``: comparten base pero la diferencia no clasifica en lo anterior.

No se incluyen targets anatómicos que **definen** el procedimiento
(CERVICAL, TORAX, etc.) como términos de granularidad: si dos códigos
difieren en el target anatómico, son procedimientos distintos, no
granularidad.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from app.ml.retrieval_cups.catalogo import CatalogoCups

# Términos que introducen granularidad (palabra aislada, insensible a
# mayúsculas). Map term -> categoría. Lista CONSERVADORA: sólo términos que
# califican el procedimiento sin cambiarlo.
GRANULARIDAD_TERMINOS: dict[str, str] = {
    # Vía / enfoque quirúrgica
    "VIA": "via_quirurgica",
    "ABIERTA": "via_quirurgica", "ABIERTO": "via_quirurgica",
    "LAPAROSCOPICA": "via_quirurgica", "LAPAROSCOPICO": "via_quirurgica",
    "ENDOSCOPICA": "via_quirurgica", "ENDOSCOPICO": "via_quirurgica",
    "PERCUTANEA": "via_quirurgica", "PERCUTANEO": "via_quirurgica",
    "ROBOTICA": "via_quirurgica", "ROBOTICO": "via_quirurgica",
    "ROBOTIZADA": "via_quirurgica", "ASISTIDA": "via_quirurgica",
    "MANUAL": "via_quirurgica", "CONVENCIONAL": "via_quirurgica",
    "DIRECTA": "via_quirurgica",
    # Abordaje
    "ANTERIOR": "abordaje", "POSTERIOR": "abordaje",
    "LATERAL": "abordaje",
    "TRANSCANAL": "abordaje", "TRANSVAGINAL": "abordaje",
    "TRANSURETRAL": "abordaje", "TRANSDURAL": "abordaje",
    "TRANSORAL": "abordaje", "TRANSTIMPANICA": "abordaje",
    "RETROPERITONEAL": "abordaje", "SUBXIFOIDEA": "abordaje",
    "TRANSPUBLICA": "abordaje",
    # Lateralidad
    "DERECHA": "lateralidad", "IZQUIERDA": "lateralidad",
    "BILATERAL": "lateralidad", "UNILATERAL": "lateralidad",
    # Modalidad (diagnóstico vs terapéutico)
    "DIAGNOSTICA": "modalidad", "DIAGNOSTICO": "modalidad",
    "TERAPEUTICA": "modalidad", "TERAPEUTICO": "modalidad",
}

# Orden de prioridad para asignar una categoría principal a un par.
_PRIORIDAD = (
    "via_quirurgica", "abordaje", "lateralidad", "modalidad",
    "subtipo_general", "duplicado_catalogo", "otro",
)


@dataclass
class ParGranularidad:
    """Un par candidato a granularidad ambigua."""
    codigo_a: str
    desc_a: str
    codigo_b: str
    desc_b: str
    base: str               # procedimiento base compartido
    categoria: str          # categoría principal
    terminos_diff: list[str] = field(default_factory=list)  # términos que difieren
    categorias_presentes: list[str] = field(default_factory=list)


def _tokens_set(descripcion: str) -> set[str]:
    return set(re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", descripcion.upper()))


def _tokens_lista(descripcion: str) -> list[str]:
    return re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", descripcion.upper())


def _base(descripcion: str) -> str:
    """Procedimiento base: descripción con términos de granularidad retirados
    (palabra aislada)."""
    tokens = _tokens_lista(descripcion)
    base = [t for t in tokens if t not in GRANULARIDAD_TERMINOS]
    return " ".join(base)


def _es_subtipo_general(toks_a: set[str], toks_b: set[str]) -> bool:
    """Una descripción es subtipo/general de la otra (subconjunto estricto)."""
    return (toks_a < toks_b) or (toks_b < toks_a)


def _clasificar_diff(diff_tokens: set[str]) -> tuple[str, list[str]]:
    """Clasifica la diferencia entre dos descripciones por los términos de
    granularidad presentes. Devuelve (categoria, terminos_diff). Si la diff
    tiene tokens NO granularidad, el par no es candidato (categoria='__no__')."""
    granulares = [t for t in diff_tokens if t in GRANULARIDAD_TERMINOS]
    no_granulares = [t for t in diff_tokens if t not in GRANULARIDAD_TERMINOS]
    if no_granulares:
        # La diferencia incluye tokens que no son de granularidad → no es
        # granularidad ambigua (son procedimientos distintos).
        return ("__no__", [])
    if not granulares:
        return ("otro", [])
    cats = sorted({GRANULARIDAD_TERMINOS[t] for t in granulares},
                  key=lambda c: _PRIORIDAD.index(c) if c in _PRIORIDAD else 99)
    return (cats[0], sorted(granulares))


def encontrar_pares_granularidad(
    catalogo: CatalogoCups,
) -> list[ParGranularidad]:
    """Encuentra todos los pares candidatos a granularidad ambigua en el
    catálogo completo.

    Estrategia (eficiente, evita O(n²) sobre el catálogo completo):

    **Pase 1 — base-grouping (vía/abordaje/lateralidad/modalidad):**
    1. Agrupar códigos por ``base`` (descripción sin términos de
       granularidad).
    2. Dentro de cada grupo con ≥2 códigos, comparar pares: si la
       diferencia de tokens es **sólo** términos de granularidad → candidato.

    **Pase 2 — subtipo/general (subconjunto):**
    1. Agrupar códigos por prefijo (primeros 2 tokens).
    2. Dentro de cada grupo, buscar pares donde una descripción es
       subconjunto estricto de la otra (subtipo más específico o general).
       Esto captura casos como "HISTERORRAFIA" vs "HISTERORRAFIA POR
       LAPAROTOMIA" donde el cualificador no es un término de granularidad
       listado pero la relación subtipo/general es clara.

    Se deduplican pares entre pases.
    """
    vistos: set[tuple[str, str]] = set()
    pares: list[ParGranularidad] = []

    def _registrar(p: ParGranularidad) -> None:
        clave = tuple(sorted((p.codigo_a, p.codigo_b)))
        if clave in vistos:
            return
        vistos.add(clave)
        pares.append(p)

    # --- Pase 1: base-grouping ---
    grupos: dict[str, list] = {}
    for c in catalogo.codigos:
        grupos.setdefault(_base(c.descripcion), []).append(c)
    for base, codigos in grupos.items():
        if len(codigos) < 2:
            continue
        for i in range(len(codigos)):
            for j in range(i + 1, len(codigos)):
                a, b = codigos[i], codigos[j]
                toks_a, toks_b = _tokens_set(a.descripcion), _tokens_set(b.descripcion)
                if toks_a == toks_b:
                    # Descripciones idénticas (mismo procedimiento, códigos
                    # distintos) → duplicado del catálogo (problema de calidad
                    # de datos, no granularidad de enfoque).
                    _registrar(ParGranularidad(
                        codigo_a=a.codigo, desc_a=a.descripcion,
                        codigo_b=b.codigo, desc_b=b.descripcion,
                        base=base, categoria="duplicado_catalogo",
                        terminos_diff=[], categorias_presentes=["duplicado_catalogo"]))
                    continue
                diff = toks_a.symmetric_difference(toks_b)
                cat, terms = _clasificar_diff(diff)
                if cat == "__no__":
                    continue
                cats_presentes = sorted(
                    {GRANULARIDAD_TERMINOS[t] for t in diff if t in GRANULARIDAD_TERMINOS},
                    key=lambda c: _PRIORIDAD.index(c) if c in _PRIORIDAD else 99,
                )
                if cat == "otro" and _es_subtipo_general(toks_a, toks_b):
                    cat = "subtipo_general"
                    cats_presentes = ["subtipo_general"]
                _registrar(ParGranularidad(
                    codigo_a=a.codigo, desc_a=a.descripcion,
                    codigo_b=b.codigo, desc_b=b.descripcion,
                    base=base, categoria=cat,
                    terminos_diff=terms, categorias_presentes=cats_presentes))

    # --- Pase 2: subtipo/general por subconjunto (primer token) ---
    # Agrupar por primer token captura "HISTERORRAFIA" vs "HISTERORRAFIA POR
    # LAPAROTOMIA" (ambas comparten la cabeza). Tope de tamaño para evitar
    # grupos gigantes (palabras genéricas) donde O(n²) sería costoso y los
    # pares rara vez son subtipo/general.
    prefijos: dict[str, list] = {}
    for c in catalogo.codigos:
        toks = _tokens_lista(c.descripcion)
        cabeza = toks[0] if toks else ""
        prefijos.setdefault(cabeza, []).append(c)
    for cabeza, codigos in prefijos.items():
        if len(codigos) < 2 or len(codigos) > 200:
            continue
        for i in range(len(codigos)):
            for j in range(i + 1, len(codigos)):
                a, b = codigos[i], codigos[j]
                toks_a, toks_b = _tokens_set(a.descripcion), _tokens_set(b.descripcion)
                if toks_a == toks_b:
                    continue  # ya tratado en pase 1
                if not _es_subtipo_general(toks_a, toks_b):
                    continue
                base_desc = a.descripcion if len(toks_a) < len(toks_b) else b.descripcion
                _registrar(ParGranularidad(
                    codigo_a=a.codigo, desc_a=a.descripcion,
                    codigo_b=b.codigo, desc_b=b.descripcion,
                    base=_base(base_desc), categoria="subtipo_general",
                    terminos_diff=[], categorias_presentes=["subtipo_general"]))
    return pares


def es_granularidad_de_enfoque(detalle: dict, catalogo: CatalogoCups) -> bool:
    """Indica si un par del test es granularidad de **enfoque** (vía quirúrgica
    o abordaje): mismo procedimiento base y la diferencia es sólo términos de
    vía/abordaje. Usado para la métrica diagnóstica 'excluyendo granularidad
    de enfoque'."""
    cod_emp = detalle.get("codigo_cups", "")
    cod_desc = detalle.get("codigo_positivo", "")
    if not cod_desc or cod_desc == cod_emp:
        return False
    d_emp = catalogo.obtener(cod_emp)
    d_desc = catalogo.obtener(cod_desc)
    if d_emp is None or d_desc is None:
        return False
    toks_e = _tokens_set(d_emp.descripcion)
    toks_d = _tokens_set(d_desc.descripcion)
    if toks_e == toks_d:
        return True
    diff = toks_e.symmetric_difference(toks_d)
    cat, _ = _clasificar_diff(diff)
    if cat == "__no__":
        return False
    # Subtipo general o duplicado de catálogo también cuentan como enfoque
    # (granularidad del catálogo que el modelo no puede resolver).
    if cat in ("via_quirurgica", "abordaje", "subtipo_general",
               "duplicado_catalogo", "otro"):
        return True
    return False


def informe_granularidad(catalogo: CatalogoCups) -> dict:
    """Genera el informe cuantitativo de granularidad del catálogo."""
    pares = encontrar_pares_granularidad(catalogo)
    codigos_afectados = set()
    for p in pares:
        codigos_afectados.add(p.codigo_a)
        codigos_afectados.add(p.codigo_b)
    # Distribución por categoría principal.
    por_cat = Counter(p.categoria for p in pares)
    # Distribución por categoría presente (multi-etiqueta).
    por_cat_presente = Counter()
    for p in pares:
        for c in p.categorias_presentes:
            por_cat_presente[c] += 1
    # Términos que más introducen granularidad.
    terminos_freq = Counter()
    for p in pares:
        for t in p.terminos_diff:
            terminos_freq[t] += 1
    # Número de grupos (bases) con ≥2 códigos que generaron candidatos.
    bases_con_pares = {p.base for p in pares}
    total = catalogo.n_total
    return {
        "total_cups": total,
        "pares_candidatos_granularidad": len(pares),
        "codigos_afectados": len(codigos_afectados),
        "porcentaje_del_catalogo_afectado": (
            100.0 * len(codigos_afectados) / total if total else 0.0
        ),
        "distribucion_por_categoria_principal": dict(por_cat),
        "distribucion_por_categoria_presente": dict(por_cat_presente),
        "terminos_mas_frecuentes": dict(terminos_freq.most_common(20)),
        "n_grupos_con_granularidad": len(bases_con_pares),
    }
