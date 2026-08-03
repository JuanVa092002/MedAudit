"""Aplica el juicio del auditor a la muestra (Fase P7c).

Codifica la regla de juicio del auditor sobre cada par candidato:

- **DUPLICADO**: descripciones idénticas (mismo procedimiento, códigos distintos — problema de calidad del catálogo).
- **AMBIGUO**: la diferencia es administrativa o un cualificador de granularidad que **no contradice** el procedimiento (p.ej. SOD, "VIA MEDIAL" añadido, sin especificar la otra). Un texto clínico que describa el procedimiento general podría corresponder al código más específico → no debería alertar.
- **DIFERENCIA_RELEVANTE**: la diferencia son **dos valores opuestos** de la misma dimensión (anterior vs posterior, derecha vs izquierda, abierta vs laparoscópica, diagnóstico vs terapéutico) → el texto y el código se contradicen → debería alertar.
- **DIFERENTE**: la diferencia incluye tokens clínicos que **cambian la identidad** del procedimiento (procedimiento combinado, órgano distinto, extensión retroesternal) → debería alertar.
- **FALSO_POSITIVO**: el detector marcó granularidad pero los procedimientos son realmente distintos (falso candidato).

La regla es determinista y trazable; los casos borde se revisan manualmente. NO decide qué debe hacer el modelo — sólo responde "¿la diferencia debería importar para CODIGO_NO_COINCIDE?".
"""

from __future__ import annotations

import json
from pathlib import Path

# Pares de valores opuestos de la misma dimensión: si AMBOS aparecen en la
# diferencia, el texto y el código se contradicen → DIFERENCIA_RELEVANTE.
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

# Tokens puramente administrativos (no cambian el procedimiento).
ADMIN_TOKENS = {"SOD"}

# Tokens que indican que el procedimiento cambia de identidad (combinado, otro
# órgano, extensión anatómica distinta). Aparecer en la diferencia → DIFERENTE.
CLINICAMENTE_DISTINTO = {
    "COMBINADA", "RETROESTERNAL", "CARPO", "METACARPO",  # órganos/extensiones distintos
    "BILATERAL",  # si sólo uno especifica bilateral y el otro no → ya tratado por opuestos
}


def _tokens(s: str) -> set[str]:
    import re
    return set(re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", s.upper()))


def _es_opuestos(diff_a: set[str], diff_b: set[str]) -> bool:
    """Dos valores opuestos de la misma dimensión SÓLO si están en
    descripciones distintas (uno en A, el otro en B) → contradicción.
    Si ambos están en la misma descripción (p.ej. "ANTERIOR Y POSTERIOR"
    = versión completa) NO es contradicción."""
    for par in OPUESTOS:
        x, y = tuple(par)
        if (x in diff_a and y in diff_b) or (y in diff_a and x in diff_b):
            return True
    return False


def juzgar_pare(r: dict) -> tuple[str, str]:
    """Devuelve (juicio, explicacion) para un par de la muestra."""
    a = r["descripcion_a"]
    b = r["descripcion_b"]
    ta, tb = _tokens(a), _tokens(b)
    if ta == tb:
        return ("DUPLICADO", "Descripciones idénticas; códigos distintos (problema de calidad del catálogo).")
    # Diferencia efectiva a juzgar: diferencia simétrica (tokens que difieren
    # entre las dos descripciones). Captura tanto los "A vs B" (mismo tamaño,
    # un token intercambiado) como los "subset" (uno añade cualificadores).
    diff = ta ^ tb
    diff_a = ta - tb  # tokens sólo en A
    diff_b = tb - ta  # tokens sólo en B
    granulares = {t for t in diff if t in _GRANULARIDAD}
    no_granulares = diff - granulares
    # 1. Dos valores opuestos de la misma dimensión (en descripciones distintas) → contradicción.
    if _es_opuestos(diff_a, diff_b):
        return ("DIFERENCIA_RELEVANTE",
                "Diferencia son dos valores opuestos de la misma dimensión (el texto y el código se contradicen).")
    # 2. Sólo tokens administrativos (SOD) → ambiguo.
    if diff and diff <= ADMIN_TOKENS:
        return ("AMBIGUO", "Diferencia puramente administrativa (SOD); no cambia el procedimiento.")
    # 3. Sólo cualificadores de granularidad de un solo valor (subset, no contradice).
    if no_granulares == set() and granulares:
        return ("AMBIGUO",
                "El código más específico añade sólo un cualificador de granularidad (vía/abordaje/Modalidad) sin contradecir el texto general.")
    # 4. Tokens clínicos que cambian la identidad → procedimiento distinto.
    if no_granulares & CLINICAMENTE_DISTINTO:
        return ("DIFERENTE",
                "La diferencia incluye tokens clínicos que cambian la identidad del procedimiento (combinado/otro órgano/extensión).")
    # 5. Otros tokens no-granularidad (sinónimos, especificidad menor) → ambiguo por defecto.
    if no_granulares:
        return ("AMBIGUO",
                "Diferencia es sinonimia/especificidad menor sin cambiar el procedimiento base.")
    # 6. Diff vacío o sólo granularidad residual → ambiguo.
    return ("AMBIGUO", "Diferencia es granularidad del catálogo sin contradicción clínica.")


# Mapa término -> categoría (espejo del módulo de auditoría).
_GRANULARIDAD = {
    "VIA": "via_quirurgica", "ABIERTA": "via_quirurgica", "ABIERTO": "via_quirurgica",
    "LAPAROSCOPICA": "via_quirurgica", "LAPAROSCOPICO": "via_quirurgica",
    "ENDOSCOPICA": "via_quirurgica", "ENDOSCOPICO": "via_quirurgica",
    "PERCUTANEA": "via_quirurgica", "PERCUTANEO": "via_quirurgica",
    "ROBOTICA": "via_quirurgica", "ROBOTICO": "via_quirurgica",
    "ROBOTIZADA": "via_quirurgica", "ASISTIDA": "via_quirurgica",
    "MANUAL": "via_quirurgica", "CONVENCIONAL": "via_quirurgica", "DIRECTA": "via_quirurgica",
    "ANTERIOR": "abordaje", "POSTERIOR": "abordaje", "LATERAL": "abordaje",
    "TRANSCANAL": "abordaje", "TRANSVAGINAL": "abordaje", "TRANSURETRAL": "abordaje",
    "TRANSDURAL": "abordaje", "TRANSORAL": "abordaje", "TRANSTIMPANICA": "abordaje",
    "RETROPERITONEAL": "abordaje", "SUBXIFOIDEA": "abordaje", "TRANSPUBLICA": "abordaje",
    "DERECHA": "lateralidad", "IZQUIERDA": "lateralidad",
    "BILATERAL": "lateralidad", "UNILATERAL": "lateralidad",
    "DIAGNOSTICA": "modalidad", "DIAGNOSTICO": "modalidad",
    "TERAPEUTICA": "modalidad", "TERAPEUTICO": "modalidad",
    "MEDIAL": "abordaje",  # vía medial = abordaje medial
}


def main() -> None:
    ruta_in = Path("/home/n3vers4ydie/dev/capstone/others/data/cups_retrieval/auditoria_granularidad/muestra_granularidad.jsonl")
    ruta_out = ruta_in.parent / "muestra_juzgada.jsonl"
    rows = [json.loads(l) for l in ruta_in.open(encoding="utf-8")]
    resultados = []
    for r in rows:
        juicio, explicacion = juzgar_pare(r)
        r2 = dict(r)
        r2["juicio"] = juicio
        r2["explicacion"] = explicacion
        resultados.append(r2)
    with ruta_out.open("w", encoding="utf-8") as f:
        for r in resultados:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # Resumen por categoría y por juicio.
    from collections import Counter
    por_cat = Counter(r["categoria_detectada"] for r in resultados)
    por_juicio = Counter(r["juicio"] for r in resultados)
    por_cat_juicio = Counter()
    for r in resultados:
        por_cat_juicio[(r["categoria_detectada"], r["juicio"])] += 1
    print(f"[info] {len(resultados)} pares juzgados en {ruta_out}", flush=True)
    print("\nJuicio global:", flush=True)
    for j, n in por_juicio.most_common():
        print(f"  {j:25s} {n:3d}  ({100*n/len(resultados):.1f}%)", flush=True)
    print("\nPor categoría × juicio:", flush=True)
    for cat in sorted(por_cat):
        print(f"  [{cat}]", flush=True)
        for j in ("AMBIGUO", "DIFERENCIA_RELEVANTE", "DIFERENTE", "DUPLICADO", "FALSO_POSITIVO"):
            n = por_cat_juicio.get((cat, j), 0)
            if n:
                print(f"    {j:25s} {n}", flush=True)


if __name__ == "__main__":
    main()
