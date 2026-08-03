"""Evalúa el cross-encoder definitivo ya entrenado (Fase P8f, post-training).

Carga el modelo guardado en ``pairwise_definitivo/modelo`` y re-evalúa test +
adversarial, guardando detalles completos (con ``familia`` y atributos) para
análisis post-hoc. No reentrena.

Uso::

    uv run python -m app.ml.scripts.evaluar_pairwise_definitivo
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import settings
from app.ml.retrieval_cups.pairwise import (
    cargar_jsonl_pares,
    construir_clasificador,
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


def _m_dict(m) -> dict:
    return {"n": m.n, "accuracy": m.accuracy, "f1": m.f1, "mcc": m.mcc,
            "precision": m.precision, "recall": m.recall,
            "tp": m.tp, "fp": m.fp, "tn": m.tn, "fn": m.fn}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-in", type=Path, default=DIR_IN)
    parser.add_argument("--dir-out", type=Path, default=DIR_OUT)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=128)
    args = parser.parse_args()

    ruta_modelo = args.dir_out / "modelo"
    modelo, tokenizer = construir_clasificador(ruta_modelo, max_length=args.max_length)

    test = cargar_jsonl_pares(args.dir_in / "test.jsonl")
    adversarial = cargar_jsonl_pares(args.dir_in / "adversarial.jsonl")
    print(f"[info] test={len(test)} adversarial={len(adversarial)}", flush=True)

    resultados = {}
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
        for d in fp[:8]:
            print(f"    fam={d.get('familia','?')} texto=<{d['texto_clinico'][:48]}> "
                  f"cups=<{d['descripcion_cups'][:36]}>", flush=True)
        print(f"  FN ({len(fn)} mostrados):", flush=True)
        for d in fn[:8]:
            print(f"    fam={d.get('familia','?')} texto=<{d['texto_clinico'][:48]}> "
                  f"cups=<{d['descripcion_cups'][:36]}>", flush=True)
        resultados[nombre] = _m_dict(metricas)
        with (args.dir_out / f"detalles_{nombre}.jsonl").open("w", encoding="utf-8") as f:
            for d in detalles:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")

    (args.dir_out / "resultados.json").write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[info] resultados en {args.dir_out/'resultados.json'}", flush=True)


if __name__ == "__main__":
    main()
