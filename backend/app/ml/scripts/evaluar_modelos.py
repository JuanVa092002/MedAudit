"""
Evaluacion comparativa de modelos Deep Learning.

Ejemplos:
  uv run python -m app.ml.scripts.evaluar_modelos
  uv run python -m app.ml.scripts.evaluar_modelos --limit 100 --rank f1
  uv run python -m app.ml.scripts.evaluar_modelos --modelos bert-espanol,beto,roberta-biomedical,distilbert-multilingual
"""

from __future__ import annotations

import argparse
import sys

from app.ml.evaluation.runner import evaluar_varios, guardar_reporte
from app.ml.registry import construir_registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compara modelos DL del auditor medico")
    parser.add_argument(
        "--modelos",
        type=str,
        default=None,
        help="Lista separada por comas (default: todos los disponibles)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Muestras a evaluar (default 200). Usa 0 para todo el CSV.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--rank",
        type=str,
        default="f1",
        choices=[
            "f1",
            "f1_macro",
            "precision",
            "recall",
            "accuracy",
            "roc_auc",
            "pr_auc",
            "mcc",
            "balanced_accuracy",
        ],
        help="Metrica para rankear (default f1)",
    )
    parser.add_argument("--listar", action="store_true", help="Solo lista modelos del registry")
    args = parser.parse_args(argv)

    if args.listar:
        reg = construir_registry()
        print("Modelos en registry:")
        for nombre, modelo in reg.items():
            estado = "OK" if modelo.disponible else "NO DISPONIBLE"
            print(f"  - {nombre} [{estado}]  {modelo.version}")
            print(f"    {modelo.descripcion}")
        return 0

    nombres = [x.strip() for x in args.modelos.split(",")] if args.modelos else None
    limit = None if args.limit == 0 else args.limit
    print(f"Evaluando modelos={nombres or 'todos disponibles'} limit={limit or 'TODO'} rank={args.rank}")
    reporte = evaluar_varios(
        nombres=nombres,
        limit=limit,
        seed=args.seed,
        clave_ranking=args.rank,
    )
    path = guardar_reporte(reporte)
    print()
    print(reporte["tabla_markdown"])
    print()
    print(f"Ganador: {reporte['ganador']}")
    print(f"Reporte guardado: {path}")
    print(f"Markdown: {path.with_suffix('.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
