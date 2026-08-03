"""Entrena el cross-encoder definitivo sobre el dataset definitivo (Fase P8f).

- Modelo: ``roberta-base-biomedical-clinical-es`` (cross-encoder
  ``[CLS] texto_clinico [SEP] descripcion_cups_normalizada [SEP]`` → 0/1).
- Entrena sobre ``train.jsonl`` (descripción normalizada) y evalúa sobre
  ``test.jsonl`` y ``adversarial.jsonl``.
- Usa CUDA+fp16 si hay GPU; CPU en caso contrario.
- Guarda el modelo entrenado para el compositor (Fase P8g).

Uso::

    uv run python -m app.ml.scripts.entrenar_pairwise_definitivo
    uv run python -m app.ml.scripts.entrenar_pairwise_definitivo --epochs 2 --batch-size 16
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.config import settings
from app.ml.retrieval_cups.pairwise import (
    cargar_jsonl_pares,
    construir_clasificador,
    entrenar_clasificador,
    evaluar_clasificador,
    falsos,
)

DIR_IN = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "dataset_definitivo"
)
DIR_OUT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "pairwise_definitivo"
)
RUTA_BASE = Path(settings.dl_roberta_path)


def _m_dict(m) -> dict:
    return {
        "n": m.n, "accuracy": m.accuracy, "f1": m.f1, "mcc": m.mcc,
        "precision": m.precision, "recall": m.recall,
        "tp": m.tp, "fp": m.fp, "tn": m.tn, "fn": m.fn,
    }


def _submuestrear(train, n_max, semilla):
    """Submuestreo estratificado por familia: mantiene todas las familias y
    acota cada una proporcionalmente. Asegura representación de cada familia."""
    if n_max <= 0 or n_max >= len(train):
        return train
    import random as _r
    rng = _r.Random(semilla)
    from collections import defaultdict
    por_fam = defaultdict(list)
    for p in train:
        por_fam[p.familia].append(p)
    n_fam = len(por_fam)
    # Cuota por familia: proporcional al tamaño, con mínimo de 200.
    cuota = {f: max(200, int(n_max * len(lst) / len(train))) for f, lst in por_fam.items()}
    out = []
    for f, lst in por_fam.items():
        rng.shuffle(lst)
        out.extend(lst[: cuota[f]])
    rng.shuffle(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-in", type=Path, default=DIR_IN)
    parser.add_argument("--dir-out", type=Path, default=DIR_OUT)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--limite-train", type=int, default=30000,
                        help="submuestreo estratificado de train (0 = todo)")
    parser.add_argument("--guardar-modelo", action="store_true",
                        help="guarda el modelo entrenado en dir-out/modelo")
    args = parser.parse_args()

    import torch
    print(f"[info] CUDA disponible: {torch.cuda.is_available()}", flush=True)

    train = cargar_jsonl_pares(args.dir_in / "train.jsonl")
    test = cargar_jsonl_pares(args.dir_in / "test.jsonl")
    adversarial = cargar_jsonl_pares(args.dir_in / "adversarial.jsonl")
    print(f"[info] train={len(train)} test={len(test)} adversarial={len(adversarial)}", flush=True)

    if args.limite_train:
        train = _submuestrear(train, args.limite_train, 42)
        print(f"[info] train submuestreado a {len(train)} (estratificado por familia)", flush=True)

    if not RUTA_BASE.exists():
        raise SystemExit(f"Modelo base no encontrado en {RUTA_BASE}")

    modelo, tokenizer = construir_clasificador(RUTA_BASE, max_length=args.max_length)

    t0 = time.time()
    print("[info] entrenando sobre descripcion_cups_normalizada...", flush=True)
    entrenar_clasificador(
        modelo, tokenizer, train,
        epochs=args.epochs, batch_size=args.batch_size, lr=args.lr,
        max_length=args.max_length, semilla=42,
        campo_desc="descripcion_cups_normalizada",
    )
    print(f"[info] entrenamiento completado en {time.time()-t0:.1f}s", flush=True)

    args.dir_out.mkdir(parents=True, exist_ok=True)
    resultados = {"config": {"epochs": args.epochs, "batch_size": args.batch_size,
                             "lr": args.lr, "max_length": args.max_length,
                             "campo_desc": "descripcion_cups_normalizada"}}

    for nombre, bloque in (("test", test), ("adversarial", adversarial)):
        if not bloque:
            continue
        metricas, detalles = evaluar_clasificador(
            modelo, tokenizer, bloque,
            batch_size=args.batch_size, max_length=args.max_length,
            campo_desc="descripcion_cups_normalizada",
        )
        print(f"\n=== {nombre} (n={metricas.n}) ===", flush=True)
        print(f"  accuracy={metricas.accuracy:.4f} f1={metricas.f1:.4f} "
              f"mcc={metricas.mcc:.4f} precision={metricas.precision:.4f} "
              f"recall={metricas.recall:.4f}", flush=True)
        print(f"  TP={metricas.tp} FP={metricas.fp} TN={metricas.tn} FN={metricas.fn}", flush=True)
        fp = falsos(detalles, tipo="fp", n=10)
        fn = falsos(detalles, tipo="fn", n=10)
        print(f"  FP ({len(fp)} mostrados):", flush=True)
        for d in fp[:5]:
            print(f"    texto=<{d['texto_clinico'][:50]}> cups=<{d['descripcion_cups'][:40]}> "
                  f"fam={d.get('familia','?')}", flush=True)
        print(f"  FN ({len(fn)} mostrados):", flush=True)
        for d in fn[:5]:
            print(f"    texto=<{d['texto_clinico'][:50]}> cups=<{d['descripcion_cups'][:40]}> "
                  f"fam={d.get('familia','?')}", flush=True)
        resultados[nombre] = _m_dict(metricas)
        # Guardar detalles completos para análisis post-hoc.
        with (args.dir_out / f"detalles_{nombre}.jsonl").open("w", encoding="utf-8") as f:
            for d in detalles:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")

    if args.guardar_modelo:
        mp = args.dir_out / "modelo"
        print(f"[info] guardando modelo en {mp}", flush=True)
        modelo.save_pretrained(mp)
        tokenizer.save_pretrained(mp)

    (args.dir_out / "resultados.json").write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[info] resultados en {args.dir_out/'resultados.json'}", flush=True)


if __name__ == "__main__":
    main()
