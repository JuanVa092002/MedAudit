"""Genera plots del cross-encoder pairwise definitivo para el informe técnico (Fase P8).

Plots:
- Métricas TEST (accuracy/F1/MCC/precision/recall).
- Matriz de confusión TEST.
- FP/FN por familia (TEST) — dónde se concentran los errores.
- Métricas ADVERSARIAL.
- Distribución del dataset por familia (MATCH/MISMATCH).

Uso::

    uv run python -m app.ml.scripts.plot_pairwise_definitivo
    uv run python -m app.ml.scripts.plot_pairwise_definitivo --salida ../../others/docs/imgs
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

DIR_RESULTADOS = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
    / "pairwise_definitivo"
)
DIR_DEFAULT_OUT = (
    Path(__file__).resolve().parents[4] / "others" / "docs" / "imgs"
)


def _cargar_detalles(ruta: Path) -> list[dict]:
    out = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea:
                out.append(json.loads(linea))
    return out


def _plot_metricas_test(res: dict, out: Path) -> None:
    m = res["test"]
    metricas = ["accuracy", "f1", "mcc", "precision", "recall"]
    vals = [m[k] for k in metricas]
    fig, ax = plt.subplots(figsize=(6, 3.5))
    bars = ax.bar(metricas, vals, color="#1D4ED8")
    ax.set_ylim(0.98, 1.0005)
    ax.set_ylabel("Valor")
    ax.set_title(f"Cross-encoder pairwise — métricas TEST (n={m['n']})")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.0003, f"{v:.4f}",
                ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "pairwise_metricas_test.png", dpi=140)
    plt.close(fig)


def _plot_cm_test(res: dict, out: Path) -> None:
    m = res["test"]
    cm = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(["pred 0", "pred 1"])
    ax.set_yticklabels(["real 0", "real 1"])
    for (i, j), v in np.ndenumerate(cm):
        ax.text(j, i, int(v), ha="center", va="center",
                color="white" if v > cm.max() / 2 else "black", fontsize=11)
    ax.set_title(f"Matriz de confusión — TEST (n={m['n']})")
    fig.tight_layout()
    fig.savefig(out / "pairwise_cm_test.png", dpi=140)
    plt.close(fig)


def _plot_errores_por_familia(detalles: list[dict], out: Path) -> None:
    fp = Counter(d["familia"] or "?" for d in detalles if d["label"] == 0 and d["pred"] == 1)
    fn = Counter(d["familia"] or "?" for d in detalles if d["label"] == 1 and d["pred"] == 0)
    familias = sorted(set(fp) | set(fn))
    x = np.arange(len(familias))
    w = 0.4
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(x - w / 2, [fp.get(f, 0) for f in familias], w, label="FP", color="#DC2626")
    ax.bar(x + w / 2, [fn.get(f, 0) for f in familias], w, label="FN", color="#D97706")
    ax.set_xticks(x); ax.set_xticklabels(familias, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Nº errores")
    ax.set_title("Errores por familia — TEST (FP=13, FN=93)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "pairwise_errores_por_familia.png", dpi=140)
    plt.close(fig)


def _plot_metricas_adversarial(res: dict, out: Path) -> None:
    m = res["adversarial"]
    metricas = ["accuracy", "f1", "mcc", "precision", "recall"]
    vals = [m[k] for k in metricas]
    fig, ax = plt.subplots(figsize=(6, 3.5))
    bars = ax.bar(metricas, vals, color="#047857")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Valor")
    ax.set_title(f"Cross-encoder pairwise — métricas ADVERSARIAL (n={m['n']})")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.4f}",
                ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "pairwise_metricas_adversarial.png", dpi=140)
    plt.close(fig)


def _plot_dataset_por_familia(out: Path) -> None:
    """Distribución del dataset definitivo por familia (train+test)."""
    dir_ds = DIR_RESULTADOS.parent / "dataset_definitivo"
    from app.ml.retrieval_cups.pairwise import cargar_jsonl_pares
    train = cargar_jsonl_pares(dir_ds / "train.jsonl")
    test = cargar_jsonl_pares(dir_ds / "test.jsonl")
    c = Counter(p.familia for p in train + test)
    match = [c.get(f, 0) for f in [
        "match_lexico", "match_parafrasis", "match_parafrasis_contexto",
        "match_subset", "match_atributo_no_contradicado", "match_atributo_coincidente"]]
    mismatch = [c.get(f, 0) for f in [
        "mismatch_procedimiento_diferente", "mismatch_relacionado_diferente",
        "mismatch_hard_mismo_grupo", "mismatch_atributo_contradictorio",
        "mismatch_combinado_vs_simple"]]
    fig, ax = plt.subplots(figsize=(11, 4.5))
    labs = [f.replace("match_", "M·").replace("mismatch_", "X·") for f in
           ["match_lexico", "match_parafrasis", "match_parafrasis_contexto",
            "match_subset", "match_atributo_no_contradicado", "match_atributo_coincidente",
            "mismatch_procedimiento_diferente", "mismatch_relacionado_diferente",
            "mismatch_hard_mismo_grupo", "mismatch_atributo_contradictorio",
            "mismatch_combinado_vs_simple"]]
    vals = match + mismatch
    colors = ["#1D4ED8"] * 6 + ["#DC2626"] * 5
    ax.bar(range(len(labs)), vals, color=colors)
    ax.set_xticks(range(len(labs))); ax.set_xticklabels(labs, rotation=35, ha="right", fontsize=7)
    ax.set_ylabel("Nº pares")
    ax.set_title("Dataset definitivo — pares por familia (118.670 total)")
    fig.tight_layout()
    fig.savefig(out / "pairwise_dataset_por_familia.png", dpi=140)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-resultados", type=Path, default=DIR_RESULTADOS)
    parser.add_argument("--salida", type=Path, default=DIR_DEFAULT_OUT)
    args = parser.parse_args()

    res = json.loads((args.dir_resultados / "resultados.json").read_text(encoding="utf-8"))
    detalles_test = _cargar_detalles(args.dir_resultados / "detalles_test.jsonl")
    args.salida.mkdir(parents=True, exist_ok=True)

    _plot_metricas_test(res, args.salida)
    _plot_cm_test(res, args.salida)
    _plot_errores_por_familia(detalles_test, args.salida)
    _plot_metricas_adversarial(res, args.salida)
    _plot_dataset_por_familia(args.salida)
    print(f"[info] plots en {args.salida}", flush=True)


if __name__ == "__main__":
    main()
