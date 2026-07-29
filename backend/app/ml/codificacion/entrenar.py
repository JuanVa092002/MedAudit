"""Entrenamiento de la tarea DL de codificación clínica (TextCNN vs BERT).

Uso:
    uv run python -m app.ml.codificacion.entrenar --tarea grupo_cups --epochs 25
    uv run python -m app.ml.codificacion.entrenar --tarea capitulo_cie10 --solo-textcnn

Genera en ``app/ml/models/codificacion/<tarea>/`` los artefactos de ambos
modelos y el reporte comparativo ``eval_<stamp>.json/.md`` en ``app/ml/results``.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from app.ml.codificacion.bert_clasificador import ConfigBert, entrenar_bert
from app.ml.codificacion.dataset import (
    TAREAS_SOPORTADAS,
    construir_datos,
    guardar_datos,
    particionar,
)
from app.ml.codificacion.textcnn import ConfigTextCNN, entrenar_textcnn
from app.ml.metrics.clasificacion import tabla_comparacion

DIR_MODELOS = Path(__file__).resolve().parents[1] / "models" / "codificacion"
DIR_RESULTADOS = Path(__file__).resolve().parents[1] / "results"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tarea", choices=TAREAS_SOPORTADAS, default="grupo_cups")
    p.add_argument("--epochs-textcnn", type=int, default=ConfigTextCNN().epochs)
    p.add_argument("--epochs-bert", type=int, default=ConfigBert().epochs)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--solo-textcnn", action="store_true")
    p.add_argument("--solo-bert", action="store_true")
    p.add_argument("--split-por-texto", action="store_true", help="Partición sin fuga por memorización")
    p.add_argument("--cpu", action="store_true")
    return p


def main() -> None:
    args = _parser().parse_args()
    device = "cpu" if args.cpu else None

    datos = construir_datos(tarea=args.tarea, seed=args.seed)
    indice = particionar(datos, seed=args.seed, agrupar_por_texto=args.split_por_texto)
    directorio_datos = DIR_MODELOS / args.tarea
    guardar_datos(datos, indice, directorio_datos)
    textos_unicos = len({t for t in datos.textos})
    print(
        f"Tarea '{args.tarea}': {datos.n_total} pares, {len(datos.clases)} clases, "
        f"{textos_unicos} textos únicos, split_por_texto={args.split_por_texto}"
    )

    resultados: list[dict] = []
    if not args.solo_bert:
        cfg = ConfigTextCNN(epochs=args.epochs_textcnn, seed=args.seed, agrupar_por_texto=args.split_por_texto)
        m = entrenar_textcnn(
            datos, directorio_salida=directorio_datos / "textcnn", config=cfg, device=device
        )
        print("TextCNN:", json.dumps(m, ensure_ascii=False)[:300])
        resultados.append({"modelo": "textcnn-codificacion", "metricas": m})

    if not args.solo_textcnn:
        cfg = ConfigBert(epochs=args.epochs_bert, seed=args.seed, agrupar_por_texto=args.split_por_texto)
        m = entrenar_bert(
            datos, directorio_salida=directorio_datos / "bert", config=cfg, device=device
        )
        print("BERT:", json.dumps(m, ensure_ascii=False)[:300])
        resultados.append({"modelo": "bert-codificacion", "metricas": m})

    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    reporte = {
        "generado_en": datetime.now(UTC).isoformat(),
        "tarea": f"codificacion_clinica_{args.tarea}",
        "caso_negocio": (
            "Detectar errores de codificacion (CUPS/CIE-10) comparando el codigo "
            "registrado contra el predicho desde la descripcion libre."
        ),
        "dataset": "others/data/datos_unificados_validaciones.csv",
        "n_muestras": datos.n_total,
        "textos_unicos": textos_unicos,
        "split_por_texto": args.split_por_texto,
        "clases": datos.clases,
        "resultados": resultados,
        "tabla_markdown": tabla_comparacion(resultados),
        "nota_honestidad": (
            "El dataset es sintético: la mayoría de las filas repiten un número "
            "pequeño de descripciones únicas (mapeo texto->código casi determinista). "
            "Las métricas con split estratificado (sin agrupación) miden memorización, "
            "no generalización; use --split-por-texto para el número honesto."
        ),
    }
    DIR_RESULTADOS.mkdir(parents=True, exist_ok=True)
    ruta = DIR_RESULTADOS / f"eval_codificacion_{args.tarea}_{stamp}.json"
    ruta.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nComparación:\n", reporte["tabla_markdown"])
    print("Reporte guardado en:", ruta)


if __name__ == "__main__":
    main()
