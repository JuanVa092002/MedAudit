"""Runner de evaluación multi-modelo Deep Learning."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.ml.evaluation.dataset import cargar_dataset_evaluacion
from app.ml.metrics import calcular_metricas_binarias, rankear_modelos, tabla_comparacion
from app.ml.port import PuertoModeloDl
from app.ml.registry import construir_registry, listar_disponibles

DIR_RESULTADOS = Path(__file__).resolve().parent.parent / "results"


def evaluar_modelo(
    modelo: PuertoModeloDl,
    registros: list[dict],
) -> dict[str, Any]:
    y_true: list[int] = []
    y_pred: list[int] = []
    y_score: list[float] = []
    errores = 0
    t0 = time.perf_counter()

    for registro in registros:
        label = int(registro["_y_true"])
        try:
            pred = modelo.predecir(registro)
            predicho = 1 if pred.get("resultado") == "CON_INCONSISTENCIAS" else 0
            score = float(
                pred.get("score_inconsistencia")
                if pred.get("score_inconsistencia") is not None
                else modelo.score_inconsistencia(registro, pred)
            )
        except Exception:  # noqa: BLE001
            errores += 1
            predicho = 0
            score = 0.0
        y_true.append(label)
        y_pred.append(predicho)
        y_score.append(score)

    elapsed = time.perf_counter() - t0
    metricas = calcular_metricas_binarias(y_true, y_pred, y_score)
    metricas["errores_inferencia"] = errores
    metricas["segundos"] = round(elapsed, 3)
    metricas["muestras_por_segundo"] = round(len(registros) / elapsed, 2) if elapsed else None

    return {
        "modelo": modelo.nombre,
        "version": modelo.version,
        "descripcion": modelo.descripcion,
        "metricas": metricas,
    }


def evaluar_varios(
    *,
    nombres: list[str] | None = None,
    limit: int | None = 200,
    seed: int = 42,
    clave_ranking: str = "f1",
) -> dict[str, Any]:
    registry = construir_registry()
    if nombres:
        modelos = []
        for n in nombres:
            if n not in registry:
                raise KeyError(f"Modelo desconocido: {n}. Registry={list(registry)}")
            if not registry[n].disponible:
                raise RuntimeError(f"Modelo '{n}' no disponible.")
            modelos.append(registry[n])
    else:
        modelos = listar_disponibles(registry)

    if not modelos:
        raise RuntimeError("No hay modelos DL disponibles para evaluar.")

    registros = cargar_dataset_evaluacion(limit=limit, seed=seed)
    resultados = [evaluar_modelo(m, registros) for m in modelos]
    rankeados = rankear_modelos(resultados, clave_principal=clave_ranking)

    n_pos = sum(1 for r in registros if r.get("_y_true") == 1)
    reporte = {
        "generado_en": datetime.now(UTC).isoformat(),
        "tarea": (
            "deteccion_binaria_alerta_preventiva "
            "(NO_FACTURADO | SIN_SOPORTE_CLINICO | CANTIDAD_DISCORDANTE | VALIDADO=0)"
        ),
        "caso_negocio": (
            "Auditor medico digital: cruzar Historia Clinica vs prefactura "
            "y emitir alertas preventivas antes del cobro (fugas, glosas, cantidad)."
        ),
        "dataset": "others/data/datos_unificados_validaciones.csv",
        "ranking_por": clave_ranking,
        "n_muestras_evaluadas": len(registros),
        "positivos_negocio": n_pos,
        "prevalencia": round(n_pos / len(registros), 4) if registros else 0.0,
        "seed": seed,
        "pipeline": "reglas_estructurales + similitud_semantica_DL",
        "modelos_evaluados": [m.nombre for m in modelos],
        "ganador": rankeados[0]["modelo"] if rankeados else None,
        "resultados": rankeados,
        "tabla_markdown": tabla_comparacion(rankeados),
    }
    return reporte


def guardar_reporte(reporte: dict[str, Any], carpeta: Path | None = None) -> Path:
    out_dir = carpeta or DIR_RESULTADOS
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    path_json = out_dir / f"eval_{stamp}.json"
    path_md = out_dir / f"eval_{stamp}.md"

    path_json.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        f"# Evaluacion DL — {reporte['generado_en']}",
        "",
        f"- Caso: {reporte.get('caso_negocio', '')}",
        f"- Tarea: `{reporte['tarea']}`",
        f"- Dataset: `{reporte.get('dataset', '')}`",
        f"- Pipeline: `{reporte.get('pipeline', '')}`",
        f"- Muestras: **{reporte['n_muestras_evaluadas']}** "
        f"(positivos={reporte.get('positivos_negocio')}, "
        f"prevalencia={reporte.get('prevalencia')})",
        f"- Ranking por: **{reporte['ranking_por']}**",
        f"- Ganador: **{reporte['ganador']}**",
        "",
        "## Comparacion",
        "",
        reporte["tabla_markdown"],
        "",
        "## Notas de interpretacion (auditor medico)",
        "",
        "- Dataset desbalanceado (~16% positivos): prioriza **Recall**, **F1**, **PR-AUC** "
        "y **FNR** sobre accuracy cruda.",
        "- **Recall / FNR**: fugas no detectadas (NO_FACTURADO perdido) cuestan ingreso.",
        "- **Precision / FPR**: falsas alertas aumentan carga operativa de revision.",
        "- **ROC-AUC / PR-AUC**: usan `score_inconsistencia` continuo (ranking de riesgo).",
        "- Clasificacion dura mezcla **reglas estructurales** + capa semantica DL; "
        "si las reglas ya cubren el label, los 4 modelos pueden empatar en F1 y "
        "diferenciarse en AUC / latencia / alertas semanticas extra.",
        "",
    ]
    path_md.write_text("\n".join(md), encoding="utf-8")
    return path_json
