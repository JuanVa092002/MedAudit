"""Muestra estratificada de pares candidatos a granularidad (Fase P7a).

Selecciona ~130 pares de los 3.614 candidatos, distribuidos proporcionalmente
por categoría, con mínimos forzados para categorías pequeñas, y forzando
al menos un par por cada término-patrón clave (ABIERTA, ENDOSCOPICA,
LAPAROSCOPICA, PERCUTANEA, ANTERIOR, POSTERIOR, BILATERAL, UNILATERAL, SOD).

El juicio (AMBIGUO / DIFERENCIA_RELEVANTE / DIFERENTE / DUPLICADO /
FALSO_POSITIVO) se deja vacío para que el auditor lo asigne manualmente tras
inspeccionar las descripciones — no se decide automáticamente.

Uso::

    uv run python -m app.ml.scripts.muestrear_granularidad
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

DIR_AUDITORIA = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "auditoria_granularidad"
)

# Tamaño total objetivo y mínimos por categoría pequeña.
N_TOTAL = 130
MINIMOS = {
    "duplicado_catalogo": 5,
    "abordaje": 5,
    "lateralidad": 5,
    "modalidad": 5,
}
# Términos-patrón a forzar (al menos un par cuya diff incluya el término).
PATRONES_FORZADOS = [
    "ABIERTA", "ENDOSCOPICA", "LAPAROSCOPICA", "PERCUTANEA",
    "ANTERIOR", "POSTERIOR", "BILATERAL", "UNILATERAL", "SOD",
]


def _cargar_pares(ruta: Path) -> list[dict]:
    out = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea:
                out.append(json.loads(linea))
    return out


def _stratificar(pares: list[dict], semilla: int) -> list[dict]:
    """Muestra estratificada proporcional con mínimos forzados."""
    rng = random.Random(semilla)
    por_cat: dict[str, list[dict]] = defaultdict(list)
    for p in pares:
        por_cat[p["categoria"]].append(p)
    total_pares = len(pares)
    seleccion: list[dict] = []
    # Asignación proporcional.
    cuotas = {}
    for cat, lista in por_cat.items():
        cuotas[cat] = max(1, round(N_TOTAL * len(lista) / total_pares))
    # Mínimos para categorías pequeñas.
    for cat, m in MINIMOS.items():
        if cuotas.get(cat, 0) < m:
            cuotas[cat] = m
    # Normalizar al total (recortar la categoría más grande).
    exceso = sum(cuotas.values()) - N_TOTAL
    if exceso > 0 and "subtipo_general" in cuotas:
        cuotas["subtipo_general"] = max(1, cuotas["subtipo_general"] - exceso)
    for cat, n in cuotas.items():
        lista = por_cat[cat][:]
        rng.shuffle(lista)
        seleccion.extend(lista[:n])
    return seleccion


def _forzar_patrones(
    pares: list[dict], seleccion: list[dict], semilla: int,
) -> list[dict]:
    """Asegura al menos un par por término-patrón clave. Añade si falta."""
    rng = random.Random(semilla + 1)
    ya = {(p["codigo_a"], p["codigo_b"]) for p in seleccion}
    for termino in PATRONES_FORZADOS:
        if any(termino in p["terminos_diff"] or termino in p["desc_a"] or termino in p["desc_b"]
           for p in seleccion):
            continue
        # Buscar un par que contenga el término.
        cand = [p for p in pares
                 if termino in p["terminos_diff"]
                 or termino in p["desc_a"] or termino in p["desc_b"]]
        rng.shuffle(cand)
        for p in cand:
            clave = (p["codigo_a"], p["codigo_b"])
            if clave not in ya:
                seleccion.append(p)
                ya.add(clave)
                break
    return seleccion


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-entrada", type=Path, default=DIR_AUDITORIA)
    parser.add_argument("--dir-salida", type=Path, default=DIR_AUDITORIA)
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args()

    pares = _cargar_pares(args.dir_entrada / "pares_candidatos.jsonl")
    print(f"[info] {len(pares)} pares candidatos cargados", flush=True)
    seleccion = _stratificar(pares, args.semilla)
    seleccion = _forzar_patrones(pares, seleccion, args.semilla)
    # Ordenar por categoría para legibilidad.
    seleccion.sort(key=lambda p: (p["categoria"], p["codigo_a"]))
    # Campos pedidos (juicio/explicacion vacíos para el auditor).
    out = [
        {
            "codigo_a": p["codigo_a"], "descripcion_a": p["desc_a"],
            "codigo_b": p["codigo_b"], "descripcion_b": p["desc_b"],
            "categoria_detectada": p["categoria"],
            "terminos_diff": p["terminos_diff"],
            "juicio": "", "explicacion": "",
        }
        for p in seleccion
    ]
    ruta = args.dir_salida / "muestra_granularidad.jsonl"
    with ruta.open("w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # Resumen.
    from collections import Counter
    cats = Counter(r["categoria_detectada"] for r in out)
    print(f"[info] Muestra: {len(out)} pares en {ruta}", flush=True)
    for cat, n in cats.most_common():
        print(f"  {cat:25s} {n}", flush=True)
    patrones_presentes = {
        t for r in out for t in PATRONES_FORZADOS
        if t in r["terminos_diff"] or t in r["descripcion_a"] or t in r["descripcion_b"]
    }
    print(f"[info] Patrones forzados presentes: "
          f"{len(patrones_presentes)}/{len(PATRONES_FORZADOS)}", flush=True)


if __name__ == "__main__":
    main()
