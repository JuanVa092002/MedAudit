"""Métricas de clasificación para validación HC vs prefactura (Deep Learning)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    matthews_corrcoef,
    precision_recall_fscore_support,
    roc_auc_score,
)


def calcular_metricas_binarias(
    y_true: list[int] | np.ndarray,
    y_pred: list[int] | np.ndarray,
    y_score: list[float] | np.ndarray | None = None,
) -> dict[str, Any]:
    """
    Suite de métricas usada por equipos world-class en detección de inconsistencias.

    y_true / y_pred: 0 = consistente, 1 = inconsistente
    y_score: probabilidad continua (para ROC-AUC / PR-AUC)
    """
    yt = np.asarray(y_true, dtype=int)
    yp = np.asarray(y_pred, dtype=int)

    precision, recall, f1, _ = precision_recall_fscore_support(
        yt, yp, average="binary", zero_division=0
    )
    precision_macro, recall_macro, f1_macro, _ = precision_recall_fscore_support(
        yt, yp, average="macro", zero_division=0
    )
    precision_w, recall_w, f1_w, _ = precision_recall_fscore_support(
        yt, yp, average="weighted", zero_division=0
    )

    cm = confusion_matrix(yt, yp, labels=[0, 1])
    tn, fp, fn, tp = (int(x) for x in cm.ravel()) if cm.size == 4 else (0, 0, 0, 0)

    especificidad = tn / (tn + fp) if (tn + fp) else 0.0
    sensibilidad = tp / (tp + fn) if (tp + fn) else 0.0
    # Tasas críticas para auditor médico (fuga = FN caro; alerta falsa = FP operativo)
    tasa_falsos_negativos = fn / (tp + fn) if (tp + fn) else 0.0
    tasa_falsos_positivos = fp / (tn + fp) if (tn + fp) else 0.0
    valor_predictivo_negativo = tn / (tn + fn) if (tn + fn) else 0.0

    metricas: dict[str, Any] = {
        "n_muestras": len(yt),
        "positivos_reales": int(yt.sum()),
        "negativos_reales": int((yt == 0).sum()),
        "prevalencia": float(yt.mean()) if len(yt) else 0.0,
        "accuracy": float(accuracy_score(yt, yp)),
        "balanced_accuracy": float(balanced_accuracy_score(yt, yp)),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "precision_macro": float(precision_macro),
        "recall_macro": float(recall_macro),
        "f1_macro": float(f1_macro),
        "precision_weighted": float(precision_w),
        "recall_weighted": float(recall_w),
        "f1_weighted": float(f1_w),
        "especificidad": float(especificidad),
        "sensibilidad": float(sensibilidad),
        "tasa_falsos_negativos": float(tasa_falsos_negativos),
        "tasa_falsos_positivos": float(tasa_falsos_positivos),
        "npv": float(valor_predictivo_negativo),
        "mcc": float(matthews_corrcoef(yt, yp)) if len(np.unique(yt)) > 1 else 0.0,
        "matriz_confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }

    if y_score is not None and len(np.unique(yt)) > 1:
        ys = np.asarray(y_score, dtype=float)
        try:
            metricas["roc_auc"] = float(roc_auc_score(yt, ys))
        except ValueError:
            metricas["roc_auc"] = None
        try:
            metricas["pr_auc"] = float(average_precision_score(yt, ys))
        except ValueError:
            metricas["pr_auc"] = None
    else:
        metricas["roc_auc"] = None
        metricas["pr_auc"] = None

    return metricas


def calcular_metricas_multiclase(
    y_true: list[int] | np.ndarray,
    y_pred: list[int] | np.ndarray,
    clases: list[str] | None = None,
) -> dict[str, Any]:
    """Métricas para clasificación multiclase (tarea de codificación clínica).

    y_true / y_pred: índices de clase. ``clases`` (opcional) rotula filas y
    matriz de confusión; si no se da, se usan las etiquetas numéricas.
    """
    yt = np.asarray(y_true, dtype=int)
    yp = np.asarray(y_pred, dtype=int)
    precision, recall, f1, soporte = precision_recall_fscore_support(
        yt, yp, average=None, zero_division=0
    )
    precision_macro, recall_macro, f1_macro, _ = precision_recall_fscore_support(
        yt, yp, average="macro", zero_division=0
    )
    precision_w, recall_w, f1_w, _ = precision_recall_fscore_support(
        yt, yp, average="weighted", zero_division=0
    )
    etiquetas = list(clases) if clases else sorted(set(yt.tolist() + yp.tolist()))
    cm = confusion_matrix(yt, yp, labels=list(range(len(etiquetas))))
    por_clase = [
        {
            "clase": str(etiquetas[i]),
            "precision": float(precision[i]),
            "recall": float(recall[i]),
            "f1": float(f1[i]),
            "soporte": int(soporte[i]),
        }
        for i in range(len(etiquetas))
    ]
    return {
        "n_muestras": len(yt),
        "n_clases": len(etiquetas),
        "accuracy": float(accuracy_score(yt, yp)),
        "balanced_accuracy": float(balanced_accuracy_score(yt, yp)),
        "precision_macro": float(precision_macro),
        "recall_macro": float(recall_macro),
        "f1_macro": float(f1_macro),
        "precision_weighted": float(precision_w),
        "recall_weighted": float(recall_w),
        "f1_weighted": float(f1_w),
        "mcc": float(matthews_corrcoef(yt, yp)) if len(np.unique(yt)) > 1 else 0.0,
        "matriz_confusion": cm.tolist(),
        "clases": [str(c) for c in etiquetas],
        "por_clase": por_clase,
    }


def rankear_modelos(
    resultados: list[dict[str, Any]],
    clave_principal: str = "f1",
) -> list[dict[str, Any]]:
    """Ordena modelos por métrica principal (default F1; útil con clases desbalanceadas)."""

    def key_fn(item: dict) -> float:
        m = item.get("metricas") or {}
        val = m.get(clave_principal)
        return float(val) if val is not None else -1.0

    return sorted(resultados, key=key_fn, reverse=True)


def tabla_comparacion(resultados_rankeados: list[dict[str, Any]]) -> str:
    """Markdown legible para el equipo."""
    headers = [
        "rank",
        "modelo",
        "accuracy",
        "precision",
        "recall",
        "f1",
        "f1_macro",
        "roc_auc",
        "pr_auc",
        "mcc",
        "balanced_acc",
        "especificidad",
        "fnr",
        "fpr",
        "npv",
    ]
    lineas = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for i, item in enumerate(resultados_rankeados, start=1):
        m = item.get("metricas") or {}
        fila = [
            str(i),
            item.get("modelo", ""),
            _fmt(m.get("accuracy")),
            _fmt(m.get("precision")),
            _fmt(m.get("recall")),
            _fmt(m.get("f1")),
            _fmt(m.get("f1_macro")),
            _fmt(m.get("roc_auc")),
            _fmt(m.get("pr_auc")),
            _fmt(m.get("mcc")),
            _fmt(m.get("balanced_accuracy")),
            _fmt(m.get("especificidad")),
            _fmt(m.get("tasa_falsos_negativos")),
            _fmt(m.get("tasa_falsos_positivos")),
            _fmt(m.get("npv")),
        ]
        lineas.append("| " + " | ".join(fila) + " |")
    return "\n".join(lineas)


def _fmt(val: Any) -> str:
    if val is None:
        return "-"
    try:
        return f"{float(val):.4f}"
    except (TypeError, ValueError):
        return str(val)
