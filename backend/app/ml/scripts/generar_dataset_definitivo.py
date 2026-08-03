"""Genera el dataset definitivo sobre el catálogo CUPS 2026 completo (Fase P8d/e).

Pipeline:
1. Carga el catálogo (13.640 códigos).
2. Particiona los códigos en train/test agrupados (test = CUPS no vistos en
   train). Los negativos de cada partición se restringen a códigos de la
   MISMA partición → sin leakage de códigos entre splits.
3. Genera las 11 familias (6 MATCH + 5 MISMATCH) por partición.
4. Ensambia casos especiales (duplicado_catalogo / granularidad_ambigua /
   diferencia_relevante) desde los candidatos del auditor, con etiqueta
   tentativa — NO se mezclan en train/test.
5. Conserva el adversarial set separado (nunca en entrenamiento).
6. Produce el informe del dataset + verificación de leakage.

Uso::

    uv run python -m app.ml.scripts.generar_dataset_definitivo
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from app.ml.retrieval_cups.adversarial import construir_adversarial
from app.ml.retrieval_cups.auditoria_granularidad import encontrar_pares_granularidad
from app.ml.retrieval_cups.catalogo import cargar_catalogo
from app.ml.retrieval_cups.dataset_definitivo import construir_dataset_definitivo
from app.ml.retrieval_cups.familias import (
    CasoEspecial,
    ETIQUETA_TENTATIVA,
    TODAS_FAMILIAS_MISMATCH,
    TODAS_FAMILIAS_MATCH,
    TODOS_ESPECIALES,
)
from app.ml.retrieval_cups.juicio_granularidad import juzgar_pare
from app.ml.retrieval_cups.pairwise import EjemploPairwise, guardar_jsonl_pares

DIR_OUT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "dataset_definitivo"
)


def _particionar(codigos: list[str], *, pct_test: float = 0.2, semilla: int = 42,
                 ) -> tuple[list[str], list[str]]:
    rng = random.Random(semilla)
    cods = sorted(codigos)
    rng.shuffle(cods)
    n_test = int(len(cods) * pct_test)
    return cods[n_test:], cods[:n_test]


def _casos_especiales(catalogo) -> list[EjemploPairwise]:
    """Genera los casos especiales desde los candidatos del auditor + regla de
    juicio. Etiqueta tentativa (no se mezclan en train/test)."""
    pares_cand = encontrar_pares_granularidad(catalogo)
    out: list[EjemploPairwise] = []
    for p in pares_cand:
        ca = catalogo.obtener(p.codigo_a)
        cb = catalogo.obtener(p.codigo_b)
        if ca is None or cb is None:
            continue
        j = juzgar_pare(ca.descripcion, cb.descripcion)
        caso = None
        if j.juicio == "DUPLICADO":
            caso = "duplicado_catalogo"
        elif j.juicio == "AMBIGUO":
            caso = "granularidad_ambigua"
        elif j.juicio == "DIFERENCIA_RELEVANTE":
            caso = "diferencia_relevante"
        if caso is None:
            continue  # DIFERENTE: no es caso especial de granularidad
        caso_enum = {
            "duplicado_catalogo": CasoEspecial.DUPLICADO_CATALOGO,
            "granularidad_ambigua": CasoEspecial.GRANULARIDAD_AMBIGUA,
            "diferencia_relevante": CasoEspecial.DIFERENCIA_RELEVANTE,
        }[caso]
        etiqueta = ETIQUETA_TENTATIVA[caso_enum]
        out.append(EjemploPairwise(
            id=f"esp-{p.codigo_a}-{p.codigo_b}",
            texto_clinico=ca.descripcion,  # texto = desc del código A (placeholder)
            descripcion_cups=cb.descripcion,
            codigo_positivo=p.codigo_a, codigo_cups=p.codigo_b,
            label=etiqueta, dificultad="especial", tipo_neg="especial",
            tipo_positivo=caso,
            descripcion_cups_normalizada=cb.descripcion,
            familia=caso,
        ))
    return out


def _verificar_leakage(train: list[EjemploPairwise], test: list[EjemploPairwise]) -> dict:
    """Verifica que ningún CUPS aparezca como código (positivo o emparejado)
    en ambos splits."""
    def codigos(pares):
        s = set()
        for p in pares:
            s.add(p.codigo_positivo)
            s.add(p.codigo_cups)
        return s
    ct, ce = codigos(train), codigos(test)
    inter = ct & ce
    return {
        "codigos_train": len(ct),
        "codigos_test": len(ce),
        "interseccion": len(inter),
        "leakage": len(inter) > 0,
        "ejemplo_interseccion": sorted(inter)[:5],
    }


def _informe(train, test, adversarial, especiales, leakage) -> dict:
    def por_familia(pares):
        return dict(Counter(p.familia for p in pares))
    def por_label(pares):
        c = Counter(p.label for p in pares)
        return {"0": c.get(0, 0), "1": c.get(1, 1)}
    def por_attr(pares):
        return dict(Counter(p.atributo_dim for p in pares if p.atributo_dim))
    def por_hard_neg(pares):
        return dict(Counter(p.dificultad for p in pares if p.label == 1))
    inf = {
        "total_pares": len(train) + len(test),
        "matches": sum(1 for p in train + test if p.label == 0),
        "mismatches": sum(1 for p in train + test if p.label == 1),
        "train": {
            "n": len(train), "por_familia": por_familia(train),
            "distribucion_clases": por_label(train),
            "por_categoria_hard_negative": por_hard_neg(train),
            "por_tipo_atributo": por_attr(train),
        },
        "test": {
            "n": len(test), "por_familia": por_familia(test),
            "distribucion_clases": por_label(test),
            "por_categoria_hard_negative": por_hard_neg(test),
            "por_tipo_atributo": por_attr(test),
        },
        "adversarial": {
            "n": len(adversarial), "distribucion_clases": por_label(adversarial),
        },
        "casos_especiales": {
            "n": len(especiales),
            "por_tipo": dict(Counter(p.familia for p in especiales)),
        },
        "CUPS_train": leakage["codigos_train"],
        "CUPS_test": leakage["codigos_test"],
        "leakage": leakage,
        "familias_esperadas": {
            "match": TODAS_FAMILIAS_MATCH,
            "mismatch": TODAS_FAMILIAS_MISMATCH,
            "especiales": TODOS_ESPECIALES,
        },
    }
    return inf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-salida", type=Path, default=DIR_OUT)
    parser.add_argument("--pct-test", type=float, default=0.2)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--limite", type=int, default=0,
                        help="limitar códigos (debug); 0 = catálogo completo")
    args = parser.parse_args()

    cat = cargar_catalogo()
    codigos = [c.codigo for c in cat.codigos]
    if args.limite:
        codigos = codigos[: args.limite]
    print(f"[info] catálogo: {len(codigos)} códigos", flush=True)

    cod_train, cod_test = _particionar(codigos, pct_test=args.pct_test, semilla=args.semilla)
    print(f"[info] partición: train={len(cod_train)} test={len(cod_test)}", flush=True)

    print("[info] generando pares train...", flush=True)
    train = construir_dataset_definitivo(cat, cod_train, semilla=args.semilla)
    print(f"[info] generando pares test...", flush=True)
    test = construir_dataset_definitivo(cat, cod_test, semilla=args.semilla + 1)

    print("[info] ensamblando casos especiales...", flush=True)
    especiales = _casos_especiales(cat)

    print("[info] construyendo adversarial...", flush=True)
    adversarial = construir_adversarial(cat)
    for p in adversarial:
        p.familia = "adversarial"

    # Guardar
    args.dir_salida.mkdir(parents=True, exist_ok=True)
    guardar_jsonl_pares(train, args.dir_salida / "train.jsonl")
    guardar_jsonl_pares(test, args.dir_salida / "test.jsonl")
    guardar_jsonl_pares(adversarial, args.dir_salida / "adversarial.jsonl")
    guardar_jsonl_pares(especiales, args.dir_salida / "casos_especiales.jsonl")

    # Verificación de leakage
    leakage = _verificar_leakage(train, test)
    inf = _informe(train, test, adversarial, especiales, leakage)
    (args.dir_salida / "informe.json").write_text(
        json.dumps(inf, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Resumen a consola
    print(f"\n=== Informe dataset definitivo ===", flush=True)
    print(f"total_pares: {inf['total_pares']}", flush=True)
    print(f"matches (0): {inf['matches']}  mismatches (1): {inf['mismatches']}", flush=True)
    print(f"train: {inf['train']['n']}  test: {inf['test']['n']}", flush=True)
    print(f"CUPS_train: {inf['CUPS_train']}  CUPS_test: {inf['CUPS_test']}", flush=True)
    print(f"leakage: {leakage['leakage']}  interseccion={leakage['interseccion']}", flush=True)
    print(f"adversarial: {inf['adversarial']['n']}", flush=True)
    print(f"casos_especiales: {inf['casos_especiales']['n']} {inf['casos_especiales']['por_tipo']}", flush=True)
    print("\ntrain por_familia:", flush=True)
    for f, n in sorted(inf["train"]["por_familia"].items()):
        print(f"  {f:42s} {n}", flush=True)
    print(f"\ntrain clases: {inf['train']['distribucion_clases']}", flush=True)
    print(f"test  clases: {inf['test']['distribucion_clases']}", flush=True)
    print(f"\n[info] informe en {args.dir_salida/'informe.json'}", flush=True)


if __name__ == "__main__":
    main()
