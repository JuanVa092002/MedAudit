"""Auditoría cuantitativa de granularidad del catálogo CUPS 2026 (Fase P6b).

Escanea el catálogo COMPLETO (13.640 códigos) y produce un informe con:
- ``total_cups``
- ``pares_candidatos_granularidad``
- ``porcentaje_del_catalogo_afectado``
- ``distribución_por_tipo_de_granularidad``
- ``términos_que_introducen_la_granularidad``

Importante: esto produce **candidatos para inspección**, no una verdad
absoluta. No se convierte en regla de negocio. Sólo cuantifica el
problema para decidir la política basándose en datos.

Uso::

    uv run python -m app.ml.scripts.auditar_granularidad_cups
    uv run python -m app.ml.scripts.auditar_granularidad_cups --muestra 50

Salidas en ``others/data/cups_retrieval/auditoria_granularidad/``.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from app.ml.retrieval_cups.auditoria_granularidad import (
    GRANULARIDAD_TERMINOS,
    encontrar_pares_granularidad,
    informe_granularidad,
)
from app.ml.retrieval_cups.catalogo import cargar_catalogo

DIR_SALIDA_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "auditoria_granularidad"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-salida", type=Path, default=DIR_SALIDA_DEFAULT)
    parser.add_argument("--muestra", type=int, default=0,
                        help="Si >0, imprime N pares de ejemplo por categoría.")
    args = parser.parse_args()

    args.dir_salida.mkdir(parents=True, exist_ok=True)
    print("[info] Cargando catálogo CUPS 2026 completo...", flush=True)
    catalogo = cargar_catalogo()
    print(f"[info] Catálogo: {catalogo.n_total} códigos", flush=True)

    print("[info] Buscando pares candidatos a granularidad ambigua...", flush=True)
    pares = encontrar_pares_granularidad(catalogo)
    inf = informe_granularidad(catalogo)

    # --- Informe ---
    print("\n" + "=" * 64, flush=True)
    print("INVENTARIO CUANTITATIVO DE GRANULARIDAD DEL CATÁLOGO CUPS 2026", flush=True)
    print("=" * 64, flush=True)
    print(f"total_cups                              : {inf['total_cups']}", flush=True)
    print(f"pares_candidatos_granularidad           : {inf['pares_candidatos_granularidad']}",
          flush=True)
    print(f"codigos_afectados                      : {inf['codigos_afectados']}", flush=True)
    print(f"porcentaje_del_catalogo_afectado       : "
          f"{inf['porcentaje_del_catalogo_afectado']:.2f}%", flush=True)
    print(f"n_grupos_con_granularidad              : {inf['n_grupos_con_granularidad']}",
          flush=True)

    print("\nDistribución por tipo de granularidad (categoría principal):", flush=True)
    for cat, n in sorted(inf["distribucion_por_categoria_principal"].items(),
                         key=lambda x: -x[1]):
        print(f"  {cat:30s} {n}", flush=True)

    print("\nDistribución por categoría presente (multi-etiqueta):", flush=True)
    for cat, n in sorted(inf["distribucion_por_categoria_presente"].items(),
                         key=lambda x: -x[1]):
        print(f"  {cat:30s} {n}", flush=True)

    print("\nTérminos que más introducen la granularidad:", flush=True)
    for term, n in inf["terminos_mas_frecuentes"].items():
        cat = GRANULARIDAD_TERMINOS.get(term, "?")
        print(f"  {term:20s} ({cat:18s}) {n}", flush=True)

    # --- Muestra de ejemplo ---
    if args.muestra > 0:
        por_cat: dict[str, list] = {}
        for p in pares:
            por_cat.setdefault(p.categoria, []).append(p)
        print(f"\nMuestra de {args.muestra} pares por categoría:", flush=True)
        for cat, lista in por_cat.items():
            print(f"\n[{cat}] ({len(lista)} pares)", flush=True)
            for p in lista[:args.muestra]:
                print(f"  {p.codigo_a} '{p.desc_a[:45]}'", flush=True)
                print(f"  {p.codigo_b} '{p.desc_b[:45]}'", flush=True)
                if p.terminos_diff:
                    print(f"    términos diff: {', '.join(p.terminos_diff)}", flush=True)
                print(flush=True)

    # --- Guardar ---
    out = {
        "total_cups": inf["total_cups"],
        "pares_candidatos_granularidad": inf["pares_candidatos_granularidad"],
        "codigos_afectados": inf["codigos_afectados"],
        "porcentaje_del_catalogo_afectado": inf["porcentaje_del_catalogo_afectado"],
        "distribucion_por_categoria_principal": inf["distribucion_por_categoria_principal"],
        "distribucion_por_categoria_presente": inf["distribucion_por_categoria_presente"],
        "terminos_mas_frecuentes": inf["terminos_mas_frecuentes"],
        "n_grupos_con_granularidad": inf["n_grupos_con_granularidad"],
    }
    (args.dir_salida / "informe_granularidad.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    # Guardar también los pares completos para inspección posterior.
    pares_json = [
        {"codigo_a": p.codigo_a, "desc_a": p.desc_a,
         "codigo_b": p.codigo_b, "desc_b": p.desc_b,
         "base": p.base, "categoria": p.categoria,
         "terminos_diff": p.terminos_diff,
         "categorias_presentes": p.categorias_presentes}
        for p in pares
    ]
    (args.dir_salida / "pares_candidatos.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pares_json) + "\n",
        encoding="utf-8")
    print(f"\n[OK] Informe en {args.dir_salida / 'informe_granularidad.json'}", flush=True)
    print(f"[OK] {len(pares_json)} pares en {args.dir_salida / 'pares_candidatos.jsonl'}",
          flush=True)


if __name__ == "__main__":
    main()
