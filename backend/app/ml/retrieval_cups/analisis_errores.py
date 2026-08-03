"""Análisis categorizado de errores del clasificador pairwise v3 (Fase P5d).

Categoriza los falsos positivos y falsos negativos por **causa** y reporta
métricas globales y excluyendo los casos de **granularidad ambigua** del
catálogo (subtipo/general: dos CUPS con descripciones casi idénticas).

Convención ``CODIGO_NO_COINCIDE`` (label 1 = no coinciden = alerta):
- **FN** (label=1, pred=0): mismatch no detectado. Categorías:
  - ``granularidad_subtipo_general``: el CUPS emparejado tiene una
    descripción casi idéntica a la del procedimiento que el texto describe
    (Jaccard ≥ 0.85). La etiqueta exige distinguir una granularidad que el
    texto no expresa claramente.
  - ``paraphrase``: el texto es una paráfrasis que diverge léxicamente.
  - ``contexto``: el texto lleva contexto/ruido que confunde al modelo.
  - ``abreviacion``: el texto usa una abreviatura no resuelta.
  - ``otro``.
- **FP** (label=0, pred=1): coincidencia marcada como mismatch. Categorías:
  - ``ruido_administrativo``: la descripción oficial tiene contenido
    técnico/administrativo (paréntesis, SOD) que no aparece en el texto.
  - ``paraphrase``: el texto es una paráfrasis difícil.
  - ``procedimiento_relacionado``: (poco común en FP) el match se confunde
    con un procedimiento vecino.
  - ``vocabulario_similar``: vocabulario compartido que confunde.
  - ``otro``.

La categorización es heurística (solapamiento de tokens + jerarquía CUPS) y
determinista. Es una herramienta de **auditoría**: no se aplica ningún
post-filtro jerárquico (los casos casi-idénticos se documentan, no se
ocultan). La métrica "excluyendo granularidad" **no sustituye** a la global;
se reportan ambas para responder: ¿el modelo falla por no entender el
procedimiento, o porque la etiqueta exige una granularidad ambigua?
"""

from __future__ import annotations

import re

from app.ml.retrieval_cups.catalogo import CatalogoCups
from app.ml.retrieval_cups.normalizacion import tiene_ruido_administrativo

_UMBRAL_CASI_IDENTICA = 0.85
_UMBRAL_VOCAB_SIMILAR = 0.40


def _tokens(texto: str) -> set[str]:
    return set(re.findall(r"[a-záéíóúñ0-9]+", texto.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def es_granularidad_ambigua(detalle: dict, catalogo: CatalogoCups) -> bool:
    """Indica si un par es un caso de **granularidad ambigua** del catálogo:
    dos CUPS que describen el mismo procedimiento base y difieren sólo en
    un cualificador de granularidad (enfoque quirúrgico, segmento
    anatómico, lateralidad, subtipo/general).

    Heurística (no usa el modelo):
    1. Casi-idénticas: Jaccard ≥ 0.85 (descripciones duplicadas o casi).
    2. **Relación de subconjunto**: los tokens de una descripción son
       subconjunto de la otra (una es versión más específica de la otra),
       con al menos 2 tokens en común.
    3. **Prefijo común largo** (≥ 3 tokens) y diferencia sólo en los últimos
       ≤ 2 tokens (enfoque/anatomía/lateralidad).
    """
    cod_emp = detalle.get("codigo_cups", "")
    cod_desc = detalle.get("codigo_positivo", "")
    if not cod_desc or cod_desc == cod_emp:
        return False
    d_emp = catalogo.obtener(cod_emp)
    d_desc = catalogo.obtener(cod_desc)
    if d_emp is None or d_desc is None:
        return False
    t_emp = _tokens(d_emp.descripcion)
    t_desc = _tokens(d_desc.descripcion)
    if not t_emp or not t_desc:
        return False
    # 1. Casi-idénticas.
    if _jaccard(t_emp, t_desc) >= _UMBRAL_CASI_IDENTICA:
        return True
    # 2. Relación de subconjunto (una es versión más específica de la otra).
    # Vale incluso con 1 token común (p.ej. "HISTERORRAFIA" ⊂ "HISTERORRAFIA POR LAPAROTOMIA").
    if (t_emp < t_desc) or (t_desc < t_emp):
        return True
    comunes = t_emp & t_desc
    if len(comunes) < 2:
        return False
    # 3. Prefijo común largo (≥ 3 tokens), diferencia sólo en últimos ≤ 2 tokens.
    p_emp = d_emp.descripcion.lower().split()
    p_desc = d_desc.descripcion.lower().split()
    k = 0
    while k < min(len(p_emp), len(p_desc)) and p_emp[k] == p_desc[k]:
        k += 1
    if k >= 3:
        diff_emp = len(p_emp) - k
        diff_desc = len(p_desc) - k
        if diff_emp <= 2 and diff_desc <= 2:
            return True
    return False


def categorizar_fn(detalle: dict, catalogo: CatalogoCups) -> str:
    """Categoriza un falso negativo (mismatch no detectado)."""
    if es_granularidad_ambigua(detalle, catalogo):
        return "granularidad_subtipo_general"
    cod_emp = detalle.get("codigo_cups", "")
    cod_desc = detalle.get("codigo_positivo", "")
    if cod_desc and cod_desc != cod_emp and cod_desc[:2] == cod_emp[:2]:
        return "procedimiento_relacionado"
    ov_texto = _jaccard(_tokens(detalle["texto_clinico"]), _tokens(detalle["descripcion_cups"]))
    if detalle.get("dificultad") == "adversarial":
        return "contexto"
    if ov_texto >= _UMBRAL_VOCAB_SIMILAR:
        return "vocabulario_similar"
    # Detectar abreviaturas (palabras con mayúsculas/puntos en el texto).
    if re.search(r"\b[A-Z]{2,}\b", detalle["texto_clinico"]):
        return "abreviacion"
    return "otro"


def categorizar_fp(detalle: dict) -> str:
    """Categoriza un falso positivo (coincidencia marcada como mismatch)."""
    desc = detalle.get("descripcion_cups", "")
    if tiene_ruido_administrativo(desc):
        return "ruido_administrativo"
    ov = _jaccard(_tokens(detalle["texto_clinico"]), _tokens(detalle["descripcion_cups"]))
    if ov < _UMBRAL_VOCAB_SIMILAR:
        return "paraphrase"
    if detalle.get("dificultad") == "adversarial":
        return "contexto"
    return "otro"


def analizar_errores(
    detalles: list[dict], catalogo: CatalogoCups, *, n_ejemplos: int = 3,
) -> dict:
    """Cuenta errores por categoría (separando FP y FN) y guarda ejemplos."""
    fp_counts: dict[str, int] = {}
    fn_counts: dict[str, int] = {}
    fp_ej: dict[str, list[dict]] = {}
    fn_ej: dict[str, list[dict]] = {}
    n_gran_ambigua = 0
    for d in detalles:
        if d["label"] == d["pred"]:
            continue
        if es_granularidad_ambigua(d, catalogo):
            n_gran_ambigua += 1
        if d["label"] == 1 and d["pred"] == 0:  # FN
            cat = categorizar_fn(d, catalogo)
            fn_counts[cat] = fn_counts.get(cat, 0) + 1
            fn_ej.setdefault(cat, []).append(d)
        elif d["label"] == 0 and d["pred"] == 1:  # FP
            cat = categorizar_fp(d)
            fp_counts[cat] = fp_counts.get(cat, 0) + 1
            fp_ej.setdefault(cat, []).append(d)
    return {
        "fp": fp_counts, "fn": fn_counts,
        "ejemplos_fp": {k: v[:n_ejemplos] for k, v in fp_ej.items()},
        "ejemplos_fn": {k: v[:n_ejemplos] for k, v in fn_ej.items()},
        "n_fp": sum(fp_counts.values()), "n_fn": sum(fn_counts.values()),
        "n_granularidad_ambigua": n_gran_ambigua,
    }


def filtrar_granularidad_ambigua(
    detalles: list[dict], catalogo: CatalogoCups,
) -> list[dict]:
    """Devuelve los detalles sin los pares de granularidad ambigua (subtipo/
    general con descripciones casi idénticas). Para reportar la métrica
    excluyendo esos casos."""
    return [d for d in detalles if not es_granularidad_ambigua(d, catalogo)]


def calcular_metricas_sobre(detalles: list[dict]) -> dict:
    """Recomputa métricas (accuracy, F1, MCC, precision, recall, matriz)
    sobre una lista de detalles (ya filtrada o no). Clase alerta = 1."""
    from sklearn.metrics import (
        accuracy_score, f1_score, matthews_corrcoef,
        precision_score, recall_score,
    )
    y = [d["label"] for d in detalles]
    p = [d["pred"] for d in detalles]
    tp = sum(1 for t, q in zip(y, p) if t == 1 and q == 1)
    fp = sum(1 for t, q in zip(y, p) if t == 0 and q == 1)
    tn = sum(1 for t, q in zip(y, p) if t == 0 and q == 0)
    fn = sum(1 for t, q in zip(y, p) if t == 1 and q == 0)
    return {
        "n": len(detalles),
        "accuracy": accuracy_score(y, p) if y else 0.0,
        "f1": f1_score(y, p, zero_division=0),
        "mcc": matthews_corrcoef(y, p) if len(set(y)) > 1 and len(set(p)) > 1 else 0.0,
        "precision": precision_score(y, p, zero_division=0),
        "recall": recall_score(y, p, zero_division=0),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
    }
