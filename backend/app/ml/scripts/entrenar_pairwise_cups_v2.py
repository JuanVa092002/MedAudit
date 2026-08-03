"""Entrena el clasificador pairwise v2 para CODIGO_NO_COINCIDE (Fase P4f).

Segunda iteración: dataset con paráfrasis reales (no sólo léxicas), split
agrupado por CUPS (no vistos en test), conjunto adversarial hand-crafted, y
análisis categorizado de FP/FN. Mantiene la arquitectura cross-encoder
``[CLS] texto_clinico [SEP] descripcion_CUPS [SEP]`` sobre
``roberta-base-biomedical-clinical-es``.

Convención ``CODIGO_NO_COINCIDE``: 0 = coinciden, 1 = no coinciden (alerta).
Las métricas se reportan sobre la clase alerta (label 1 = no coinciden):
recall = de los mismatches reales, cuántos detectamos; precision = de los
marcados, cuántos son reales.

Uso::

    uv run python -m app.ml.scripts.entrenar_pairwise_cups_v2
    uv run python -m app.ml.scripts.entrenar_pairwise_cups_v2 --n-codigos 300 --epochs 1
    uv run python -m app.ml.scripts.entrenar_pairwise_cups_v2 --base beto

Salidas en ``others/data/cups_retrieval/pairwise_v2/``.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.config import settings
from app.ml.retrieval_cups.adversarial import construir_adversarial
from app.ml.retrieval_cups.analisis_errores import analizar_errores
from app.ml.retrieval_cups.catalogo import CatalogoCups, cargar_catalogo
from app.ml.retrieval_cups.pairwise import (
    construir_clasificador,
    construir_pares_v2,
    entrenar_clasificador,
    evaluar_clasificador,
    guardar_jsonl_pares,
    particionar_por_codigo,
)

DIR_DATOS_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
)
DIR_SALIDA_DEFAULT = DIR_DATOS_DEFAULT / "pairwise_v2"
ENCODERS = {
    "roberta-biomedical": Path(settings.dl_roberta_path),
    "beto": Path(settings.dl_beto_path),
}


def _seleccionar_codigos(catalogo: CatalogoCups, n: int, excluir: set[str], semilla: int) -> list[str]:
    """Selecciona ``n`` códigos con vecinos suficientes para hard negatives,
    excluyendo ``excluir`` (p.ej. los del set adversarial). Determinista."""
    import random
    rng = random.Random(semilla)
    # Solo códigos cuyo grupo tiene >= 3 códigos (para hard negatives).
    candidatos = [
        c.codigo for c in catalogo.codigos
        if c.codigo not in excluir and len(catalogo.vecinos_de_grupo(c.codigo)) >= 3
    ]
    rng.shuffle(candidatos)
    return candidatos[:n]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-salida", type=Path, default=DIR_SALIDA_DEFAULT)
    parser.add_argument("--base", default="roberta-biomedical", choices=list(ENCODERS))
    parser.add_argument("--n-codigos", type=int, default=200)
    parser.add_argument("--n-pos", type=int, default=3, help="Positivos por CUPS")
    parser.add_argument("--n-hard", type=int, default=2)
    parser.add_argument("--n-soft", type=int, default=1)
    parser.add_argument("--pct-test", type=float, default=0.2)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--guardar-modelo", action="store_true")
    args = parser.parse_args()

    args.dir_salida.mkdir(parents=True, exist_ok=True)
    catalogo = cargar_catalogo()
    print(f"[info] Catálogo: {catalogo.n_total} códigos", flush=True)

    # --- Set adversarial (códigos a excluir del train/test) ---
    adversarial = construir_adversarial(catalogo)
    codigos_adv = {p.codigo_cups for p in adversarial}
    print(f"[info] Set adversarial: {len(adversarial)} pares "
          f"({len(codigos_adv)} códigos)", flush=True)

    # --- Seleccionar códigos y construir dataset v2 ---
    codigos = _seleccionar_codigos(catalogo, args.n_codigos, codigos_adv, args.semilla)
    print(f"[info] Seleccionados {len(codigos)} códigos (excluyendo adversarial)",
          flush=True)
    pares = construir_pares_v2(
        catalogo, codigos,
        n_positivos=args.n_pos, n_hard=args.n_hard, n_soft=args.n_soft,
        semilla=args.semilla,
    )
    n_coinciden = sum(1 for p in pares if p.label == 0)
    n_no_coinciden = sum(1 for p in pares if p.label == 1)
    print(f"[info] {len(pares)} pares (coinciden={n_coinciden} "
          f"no_coinciden={n_no_coinciden} ratio="
          f"{n_no_coinciden/max(n_coinciden,1):.2f}:1)", flush=True)

    # --- Split por codigo_positivo (CUPS no vistos en test) ---
    split = particionar_por_codigo(pares, pct_test=args.pct_test, semilla=args.semilla)
    print(f"[info] Split: TRAIN={len(split.train)} ({len(split.codigos_train)} "
          f"CUPS) TEST={len(split.test)} ({len(split.codigos_test)} CUPS no vistos)",
          flush=True)
    guardar_jsonl_pares(split.train, args.dir_salida / "pares_train.jsonl")
    guardar_jsonl_pares(split.test, args.dir_salida / "pares_test.jsonl")
    guardar_jsonl_pares(adversarial, args.dir_salida / "pares_adversarial.jsonl")

    # --- Entrenar ---
    ruta_base = ENCODERS[args.base]
    if not ruta_base.exists():
        raise SystemExit(f"Modelo '{args.base}' no descargado en {ruta_base}")
    print(f"[info] Encoder base: {args.base}", flush=True)
    modelo, tokenizer = construir_clasificador(ruta_base, max_length=args.max_length)
    t0 = time.time()
    entrenar_clasificador(
        modelo, tokenizer, split.train,
        epochs=args.epochs, batch_size=args.batch_size,
        max_length=args.max_length, semilla=args.semilla,
    )
    print(f"[info] Entrenamiento completado en {time.time() - t0:.1f}s", flush=True)

    # --- Evaluar en TEST (CUPS no vistos) ---
    print("\n=== Evaluación TEST (CUPS no vistos) ===", flush=True)
    metricas, detalles = evaluar_clasificador(
        modelo, tokenizer, split.test, max_length=args.max_length,
    )
    _imprimir_metricas("TEST", metricas)
    _imprimir_errores(detalles, catalogo, args.dir_salida, "test", args.base)

    # --- Evaluar en set adversarial ---
    print("\n=== Evaluación ADVERSARIAL (texto con ruido/contexto) ===", flush=True)
    metricas_adv, detalles_adv = evaluar_clasificador(
        modelo, tokenizer, adversarial, max_length=args.max_length,
    )
    _imprimir_metricas("ADVERSARIAL", metricas_adv)
    _imprimir_errores(detalles_adv, catalogo, args.dir_salida, "adversarial", args.base)

    # --- Guardar métricas ---
    out = {
        "encoder": args.base, "n_codigos": args.n_codigos,
        "n_pos": args.n_pos, "n_hard": args.n_hard, "n_soft": args.n_soft,
        "epochs": args.epochs,
        "test": _metricas_dict(metricas),
        "adversarial": _metricas_dict(metricas_adv),
    }
    (args.dir_salida / f"metricas_{args.base}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] Métricas en {args.dir_salida / f'metricas_{args.base}.json'}",
          flush=True)

    if args.guardar_modelo:
        ruta_modelo = Path(settings.dl_roberta_path).parent / f"cups_pairwise_v2_{args.base}"
        modelo.save_pretrained(str(ruta_modelo))
        tokenizer.save_pretrained(str(ruta_modelo))
        print(f"[OK] Modelo guardado en {ruta_modelo}", flush=True)


def _metricas_dict(m) -> dict:
    return {
        "n": m.n, "accuracy": m.accuracy, "f1": m.f1, "mcc": m.mcc,
        "precision": m.precision, "recall": m.recall,
        "tp": m.tp, "fp": m.fp, "tn": m.tn, "fn": m.fn,
    }


def _imprimir_metricas(nombre: str, m) -> None:
    # Métricas sobre la clase alerta (label 1 = no coinciden).
    print(
        f"  {nombre} (n={m.n}): accuracy={m.accuracy:.4f} "
        f"F1(no-coinciden)={m.f1:.4f} MCC={m.mcc:.4f} "
        f"precision={m.precision:.4f} recall={m.recall:.4f}",
        flush=True,
    )
    print(f"    matriz: TP(no-coinciden)={m.tp} FP={m.fp} TN(coinciden)={m.tn} FN={m.fn}",
          flush=True)


def _imprimir_errores(detalles, catalogo, dir_salida, tag, base) -> None:
    analisis = analizar_errores(detalles, catalogo, n_ejemplos=3)
    print(f"  Errores: FP={analisis['n_fp']} FN={analisis['n_fn']}", flush=True)
    if analisis["fn"]:
        print("  FN por categoría:", flush=True)
        for cat, n in sorted(analisis["fn"].items(), key=lambda x: -x[1]):
            print(f"    [{cat}] {n}", flush=True)
            for d in analisis["ejemplos_fn"].get(cat, []):
                print(f"      q='{d['texto_clinico'][:65]}' | cups="
                      f"'{d['descripcion_cups'][:40]}' | cod_desc="
                      f"{d.get('codigo_positivo','?')} cod_cups={d['codigo_cups']}",
                      flush=True)
    if analisis["fp"]:
        print("  FP por categoría:", flush=True)
        for cat, n in sorted(analisis["fp"].items(), key=lambda x: -x[1]):
            print(f"    [{cat}] {n}", flush=True)
            for d in analisis["ejemplos_fp"].get(cat, []):
                print(f"      q='{d['texto_clinico'][:65]}' | cups="
                      f"'{d['descripcion_cups'][:40]}' | cod={d['codigo_cups']}",
                      flush=True)
    (dir_salida / f"analisis_errores_{base}_{tag}.json").write_text(
        json.dumps(analisis, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")


if __name__ == "__main__":
    main()
