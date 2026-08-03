"""Entrena el clasificador pairwise para CODIGO_NO_COINCIDE (Fase P).

Reformulación: dado que ya tenemos ``codigo_cups_facturado``, la tarea DL se
reduce a semantic textual matching binario
``(descripcion_clinica, descripcion_cups_oficial) -> 0/1``. Este script:

1. Carga los contrastivos ya generados (``contrastivos.jsonl``) + el catálogo
   CUPS 2026.
2. Construye pares (positivo + hard/soft negatives) usando solo ``easy``
   (queries limpias que mencionan el procedimiento).
3. Split agrupado por ``codigo_positivo`` (CUPS no vistos en test).
4. Entrena ``roberta-base-biomedical-clinical-es`` (o BETO) como cross-encoder
   binario en CPU.
5. Evalúa Accuracy / F1 / MCC / Precision / Recall + matriz de confusión.
6. Inspecciona falsos positivos y falsos negativos.

Requiere haber generado el dataset::

    uv run python -m app.ml.scripts.generar_dataset_cups --limite 1000 --sin-descarga

Uso::

    uv run python -m app.ml.scripts.entrenar_pairwise_cups
    uv run python -m app.ml.scripts.entrenar_pairwise_cups --epochs 2 --base beto
    uv run python -m app.ml.scripts.entrenar_pairwise_cups --n-hard 1 --n-soft 1

Salidas en ``others/data/cups_retrieval/pairwise/``:
- ``pares_train.jsonl`` / ``pares_test.jsonl``
- ``metricas_<encoder>.json``
- ``detalles_<encoder>.jsonl`` (predicciones por ejemplo para inspección)
- modelo guardado en ``app/ml/models/cups_pairwise_<encoder>/``
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.config import settings
from app.ml.retrieval_cups.catalogo import cargar_catalogo
from app.ml.retrieval_cups.generacion import cargar_jsonl_contrastivo
from app.ml.retrieval_cups.pairwise import (
    construir_clasificador,
    construir_pares,
    entrenar_clasificador,
    evaluar_clasificador,
    falsos,
    guardar_jsonl_pares,
    particionar_por_codigo,
)

DIR_DATOS_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
)
DIR_SALIDA_DEFAULT = DIR_DATOS_DEFAULT / "pairwise"

# Encoders disponibles: ruta local + nombre.
ENCODERS = {
    "roberta-biomedical": Path(settings.dl_roberta_path),
    "beto": Path(settings.dl_beto_path),
}


def _ruta_encoder(nombre: str) -> Path:
    if nombre not in ENCODERS:
        raise SystemExit(f"Encoder '{nombre}' no disponible: {list(ENCODERS)}")
    ruta = ENCODERS[nombre]
    if not ruta.exists():
        raise SystemExit(f"Modelo '{nombre}' no descargado en {ruta}")
    return ruta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-datos", type=Path, default=DIR_DATOS_DEFAULT)
    parser.add_argument("--dir-salida", type=Path, default=DIR_SALIDA_DEFAULT)
    parser.add_argument("--base", default="roberta-biomedical",
                        choices=list(ENCODERS),
                        help="Encoder base del cross-encoder.")
    parser.add_argument("--dificultades", nargs="+", default=["easy"],
                        help="Dificultades de query a incluir (easy=limpio).")
    parser.add_argument("--n-hard", type=int, default=1)
    parser.add_argument("--n-soft", type=int, default=1)
    parser.add_argument("--pct-test", type=float, default=0.2)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--n-fp-fn", type=int, default=15,
                        help="Número de FP/FN a imprimir para inspección.")
    parser.add_argument("--guardar-modelo", action="store_true",
                        help="Guardar el modelo fine-tuneado en disco.")
    args = parser.parse_args()

    args.dir_salida.mkdir(parents=True, exist_ok=True)

    # --- 1. Cargar contrastivos + catálogo ---
    contrastivos = cargar_jsonl_contrastivo(args.dir_datos / "contrastivos.jsonl")
    if not contrastivos:
        raise SystemExit(
            f"No hay contrastivos en {args.dir_datos}. Ejecuta primero: "
            "uv run python -m app.ml.scripts.generar_dataset_cups --limite 1000 --sin-descarga"
        )
    catalogo = cargar_catalogo()
    print(f"[info] {len(contrastivos)} contrastivos, catálogo={catalogo.n_total}",
          flush=True)

    # --- 2. Construir pares ---
    pares = construir_pares(
        contrastivos, catalogo,
        dificultades=tuple(args.dificultades),
        n_hard=args.n_hard, n_soft=args.n_soft,
        semilla=args.semilla,
    )
    n_pos = sum(1 for p in pares if p.label == 1)
    n_neg = len(pares) - n_pos
    print(f"[info] {len(pares)} pares (pos={n_pos} neg={n_neg} ratio="
          f"{n_neg/max(n_pos,1):.2f}:1 neg/pos)", flush=True)

    # --- 3. Split agrupado por codigo_positivo ---
    split = particionar_por_codigo(pares, pct_test=args.pct_test, semilla=args.semilla)
    print(f"[info] Split por codigo_positivo: TRAIN={len(split.train)} "
          f"({len(split.codigos_train)} CUPS) TEST={len(split.test)} "
          f"({len(split.codigos_test)} CUPS no vistos)", flush=True)
    guardar_jsonl_pares(split.train, args.dir_salida / "pares_train.jsonl")
    guardar_jsonl_pares(split.test, args.dir_salida / "pares_test.jsonl")

    # --- 4. Construir + entrenar clasificador ---
    ruta_base = _ruta_encoder(args.base)
    print(f"[info] Encoder base: {args.base} ({ruta_base})", flush=True)
    modelo, tokenizer = construir_clasificador(ruta_base, max_length=args.max_length)
    t0 = time.time()
    entrenar_clasificador(
        modelo, tokenizer, split.train,
        epochs=args.epochs, batch_size=args.batch_size,
        max_length=args.max_length, semilla=args.semilla,
    )
    print(f"[info] Entrenamiento completado en {time.time() - t0:.1f}s", flush=True)

    # --- 5. Evaluar ---
    t0 = time.time()
    metricas, detalles = evaluar_clasificador(
        modelo, tokenizer, split.test,
        max_length=args.max_length,
    )
    print(f"[info] Evaluación en {time.time() - t0:.1f}s", flush=True)
    print(
        f"\n=== Métricas ({args.base}) TEST (n={metricas.n}) ===\n"
        f"  Accuracy : {metricas.accuracy:.4f}\n"
        f"  F1       : {metricas.f1:.4f}\n"
        f"  MCC      : {metricas.mcc:.4f}\n"
        f"  Precision: {metricas.precision:.4f}\n"
        f"  Recall   : {metricas.recall:.4f}\n"
        f"  Matriz   : TP={metricas.tp} FP={metricas.fp} "
        f"TN={metricas.tn} FN={metricas.fn}",
        flush=True,
    )

    # --- 6. Inspección de FP/FN ---
    fps = falsos(detalles, tipo="fp", n=args.n_fp_fn)
    fns = falsos(detalles, tipo="fn", n=args.n_fp_fn)
    print(f"\n--- Falsos Positivos (label=0, pred=1): {len(fps)} mostrados ---",
          flush=True)
    for d in fps:
        print(f"  [FP] q='{d['texto_clinico'][:70]}' | cups_official="
              f"'{d['descripcion_cups'][:50]}' | cod_pos={d['codigo_positivo']} "
              f"cod_neg={d['codigo_cups']} tipo={d['tipo_neg']}", flush=True)
    print(f"\n--- Falsos Negativos (label=1, pred=0): {len(fns)} mostrados ---",
          flush=True)
    for d in fns:
        print(f"  [FN] q='{d['texto_clinico'][:70]}' | cups_official="
              f"'{d['descripcion_cups'][:50]}' | cod_pos={d['codigo_positivo']}",
              flush=True)

    # --- Guardar resultados ---
    out_metricas = {
        "encoder": args.base, "n_test": metricas.n,
        "accuracy": metricas.accuracy, "f1": metricas.f1, "mcc": metricas.mcc,
        "precision": metricas.precision, "recall": metricas.recall,
        "tp": metricas.tp, "fp": metricas.fp, "tn": metricas.tn, "fn": metricas.fn,
        "n_train": len(split.train), "n_cups_train": len(split.codigos_train),
        "n_cups_test": len(split.codigos_test),
        "dificultades": args.dificultades, "n_hard": args.n_hard,
        "n_soft": args.n_soft, "epochs": args.epochs,
    }
    (args.dir_salida / f"metricas_{args.base}.json").write_text(
        json.dumps(out_metricas, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (args.dir_salida / f"detalles_{args.base}.jsonl").open("w", encoding="utf-8") as f:
        for d in detalles:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"\n[OK] Métricas en {args.dir_salida / f'metricas_{args.base}.json'}",
          flush=True)

    if args.guardar_modelo:
        ruta_modelo = Path(settings.dl_roberta_path).parent / f"cups_pairwise_{args.base}"
        modelo.save_pretrained(str(ruta_modelo))
        tokenizer.save_pretrained(str(ruta_modelo))
        print(f"[OK] Modelo guardado en {ruta_modelo}", flush=True)


if __name__ == "__main__":
    main()
