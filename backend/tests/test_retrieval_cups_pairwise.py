"""Tests del clasificador pairwise para CODIGO_NO_COINCIDE (Fase P).

No entrena (lento): verifica la construcción de pares desde contrastivos,
el split agrupado por codigo_positivo (CUPS no vistos en test), el balance
de etiquetas, la persistencia JSONL y el cálculo de métricas sobre
predicciones sintéticas (sin cargar modelo).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ml.retrieval_cups.catalogo import limpiar_catalogo
from app.ml.retrieval_cups.generacion import EjemploContrastivo
from app.ml.retrieval_cups.pairwise import (
    EjemploPairwise,
    MetricasPairwise,
    cargar_jsonl_pares,
    construir_pares,
    construir_pares_v2,
    construir_pares_v3,
    evaluar_clasificador,
    falsos,
    guardar_jsonl_pares,
    particionar_por_codigo,
)


def _mini_catalogo():
    return limpiar_catalogo([
        {"codigo": "890201", "descripcion": "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "890301", "descripcion": "CONSULTA DE CONTROL POR MEDICINA GENERAL",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "871111", "descripcion": "RADIOGRAFIA DE REJA COSTAL",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "871121", "descripcion": "RADIOGRAFIA DE TORAX",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
    ])


def _contrastivos():
    return [
        EjemploContrastivo(
            id="ctr-890201-easy-1", query="Se realiza consulta de primera vez por medicina general.",
            positivo="890201", hard_negatives=["890301"], soft_negatives=["871121"],
            dificultad="easy",
        ),
        EjemploContrastivo(
            id="ctr-871121-easy-1", query="Se solicita radiografia de torax.",
            positivo="871121", hard_negatives=["871111"], soft_negatives=["890201"],
            dificultad="easy",
        ),
        EjemploContrastivo(
            id="ctr-890301-medium-1", query="Paciente con dolor, control por medicina general.",
            positivo="890301", hard_negatives=["890201"], soft_negatives=["871111"],
            dificultad="medium",
        ),
    ]


def test_construir_pares_easy_solo_filtra_medium():
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)
    # 2 contrastivos easy × (1 pos + 1 hard + 1 soft) = 6 pares.
    assert len(pares) == 6
    labels = [p.label for p in pares]
    # Convención CODIGO_NO_COINCIDE: positivos=0 (coinciden), negativos=1 (no coinciden).
    assert labels.count(0) == 2  # 2 positivos (coinciden)
    assert labels.count(1) == 4  # 2 hard + 2 soft (no coinciden)
    # El medium se excluye.
    assert all(p.dificultad == "easy" for p in pares)


def test_construir_pares_positivo_empareja_descripcion_correcta():
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)
    pos = [p for p in pares if p.label == 0]  # positivos = coinciden = 0
    # El positivo de 890201 empareja la query con la descripción de 890201.
    p890201 = next(p for p in pos if p.codigo_positivo == "890201")
    assert p890201.codigo_cups == "890201"
    assert p890201.descripcion_cups == "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL"
    assert p890201.texto_clinico.startswith("Se realiza")


def test_construir_pares_hard_neg_es_vecino_soft_es_no_relacionado():
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)
    hard = [p for p in pares if p.tipo_neg == "hard"]
    soft = [p for p in pares if p.tipo_neg == "soft"]
    # hard de 890201 es 890301 (mismo grupo 89); soft de 890201 es 871121 (grupo 87).
    h = next(p for p in hard if p.codigo_positivo == "890201")
    assert h.codigo_cups == "890301"
    assert h.label == 1  # no coinciden
    s = next(p for p in soft if p.codigo_positivo == "890201")
    assert s.codigo_cups == "871121"
    assert s.label == 1  # no coinciden


def test_construir_pares_salta_negativos_inexistentes():
    cat = _mini_catalogo()
    contras = [EjemploContrastivo(
        id="c1", query="q", positivo="890201",
        hard_negatives=["NOEXISTE", "890301"], soft_negatives=["TAMPOCO"],
        dificultad="easy",
    )]
    pares = construir_pares(contras, cat, n_hard=2, n_soft=2)
    codigos = [p.codigo_cups for p in pares]
    assert "890201" in codigos  # positivo
    assert "890301" in codigos  # hard existente
    assert "NOEXISTE" not in codigos
    assert "TAMPOCO" not in codigos


def test_particionar_por_codigo_separa_cups_no_vistos():
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)
    split = particionar_por_codigo(pares, pct_test=0.5, semilla=42)
    # Sin solapamiento de codigo_positivo entre train y test.
    assert split.codigos_train.isdisjoint(split.codigos_test)
    assert all(p.codigo_positivo in split.codigos_train for p in split.train)
    assert all(p.codigo_positivo in split.codigos_test for p in split.test)


def test_guardar_cargar_jsonl_pares_redondo(tmp_path: Path):
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)
    ruta = tmp_path / "pares.jsonl"
    guardar_jsonl_pares(pares, ruta)
    cargados = cargar_jsonl_pares(ruta)
    assert len(cargados) == len(pares)
    assert cargados[0].texto_clinico == pares[0].texto_clinico
    assert cargados[0].label == pares[0].label


def test_evaluar_metricas_sobre_predicciones_sinteticas():
    """Verifica el cálculo de métricas sin modelo: inyecta un modelo fake
    que devuelve logits deterministas a partir de label + ruido."""
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)

    class _TokenizerFake:
        def __call__(self, a, b, **kw):
            import torch
            n = len(a)
            return {"input_ids": torch.zeros((n, 4), dtype=torch.long),
                    "attention_mask": torch.ones((n, 4), dtype=torch.long)}

    class _ModeloFake:
        def __init__(self, acierta: bool):
            self.acierta = acierta
            self.eval = lambda *_: None

        def __call__(self, **kw):
            import torch
            # logits shape (n, 2). argmax = predicción.
            labels = torch.tensor([p.label for p in self._pares])
            if self.acierta:
                # Correcto: argmax = label → logits = [1-label, label].
                logits = torch.stack([(1 - labels).float(), labels.float()], dim=1) * 10
            else:
                # Invertido: argmax = 1-label → logits = [label, 1-label].
                logits = torch.stack([labels.float(), (1 - labels).float()], dim=1) * 10
            class _O:
                logits = None
            o = _O()
            o.logits = logits
            return o

    # Caso perfecto: todas correctas.
    modelo = _ModeloFake(acierta=True)
    modelo._pares = pares
    metricas, detalles = evaluar_clasificador(modelo, _TokenizerFake(), pares)
    assert metricas.accuracy == 1.0
    assert metricas.f1 == 1.0
    assert metricas.mcc == 1.0
    assert metricas.fp == 0 and metricas.fn == 0
    # Caso todo errado: F1=0.
    modelo = _ModeloFake(acierta=False)
    modelo._pares = pares
    metricas, _ = evaluar_clasificador(modelo, _TokenizerFake(), pares)
    assert metricas.accuracy == 0.0
    assert metricas.f1 == 0.0
    assert metricas.tp == 0


def test_falsos_devuelve_fp_o_fn_correctos():
    cat = _mini_catalogo()
    pares = construir_pares(_contrastivos(), cat, dificultades=("easy",), n_hard=1, n_soft=1)

    class _TokenizerFake:
        def __call__(self, a, b, **kw):
            import torch
            n = len(a)
            return {"input_ids": torch.zeros((n, 4), dtype=torch.long),
                    "attention_mask": torch.ones((n, 4), dtype=torch.long)}

    class _ModeloInvierte:
        def __init__(self, pares): self._pares = pares
        eval = lambda self, *_: None

        def __call__(self, **kw):
            import torch
            labels = torch.tensor([p.label for p in self._pares])
            # Invertido: argmax = 1-label → logits = [label, 1-label].
            logits = torch.stack([labels.float(), (1 - labels).float()], dim=1) * 10
            class _O:
                pass
            o = _O()
            o.logits = logits
            return o

    modelo = _ModeloInvierte(pares)
    _, detalles = evaluar_clasificador(modelo, _TokenizerFake(), pares)
    fps = falsos(detalles, tipo="fp", n=5)
    fns = falsos(detalles, tipo="fn", n=5)
    # Al invertir: los coincidentes (label=0) se predicen 1 → son FP; los no-coincidentes (label=1) se predicen 0 → son FN.
    assert all(d["label"] == 0 and d["pred"] == 1 for d in fps)
    assert all(d["label"] == 1 and d["pred"] == 0 for d in fns)
    assert len(fps) == sum(1 for d in detalles if d["label"] == 0)
    assert len(fns) == sum(1 for d in detalles if d["label"] == 1)


def test_construir_pares_v2_genera_paraphrases_y_negatives():
    cat = _mini_catalogo()
    codigos = ["890201", "871121"]
    pares = construir_pares_v2(
        cat, codigos, n_positivos=3, n_hard=2, n_soft=1, semilla=42,
    )
    # Estructura: 3 positivos por código × (1 pos + hasta 2 hard + hasta 1 soft).
    # El mini-catálogo tiene pocos vecinos, así que el conteo exacto varía.
    assert len(pares) > 0
    # Convención CODIGO_NO_COINCIDE: positivos=0, negativos=1.
    assert sum(1 for p in pares if p.label == 0) == 6   # 2×3 positivos
    assert all(p.label == 1 for p in pares if p.label != 0)
    # Cada positivo empareja la paráfrasis con la descripción del propio código.
    pos = [p for p in pares if p.label == 0 and p.codigo_positivo == "871121"]
    assert len(pos) == 3
    assert all(p.codigo_cups == "871121" for p in pos)
    assert all("radiografia de torax" in p.texto_clinico for p in pos)
    # Los hard negatives son códigos distintos al positivo.
    hard = [p for p in pares if p.tipo_neg == "hard" and p.codigo_positivo == "871121"]
    assert all(p.codigo_cups != "871121" for p in hard)
    assert all(p.label == 1 for p in hard)
    # Dificultad marcada como paraphrase (v2).
    assert all(p.dificultad == "paraphrase" for p in pares)


def test_construir_pares_v2_salta_codigos_inexistentes():
    cat = _mini_catalogo()
    pares = construir_pares_v2(cat, ["890201", "NOEXISTE"], n_positivos=2, semilla=1)
    # Solo el código existente genera pares.
    assert all(p.codigo_positivo == "890201" for p in pares)
    assert len(pares) > 0


def test_construir_pares_v3_tiene_ambas_descripciones_y_positivos_mixtos():
    cat = _mini_catalogo()
    codigos = ["890201", "871121"]
    pares = construir_pares_v3(cat, codigos, n_positivos=4, frac_subset=0.5,
                              n_hard=2, n_soft=1, semilla=42)
    # Ambas descripciones presentes en cada par.
    assert all(p.descripcion_cups for p in pares)
    assert all(p.descripcion_cups_normalizada for p in pares)
    # Hay positivos tipo paraphrase y tipo subset.
    tipos = {p.tipo_positivo for p in pares if p.label == 0}
    assert "paraphrase" in tipos
    assert "subset" in tipos
    # Convención: positivos=0, negativos=1.
    assert all(p.label == 0 for p in pares if p.tipo_neg == "positivo")
    assert all(p.label == 1 for p in pares if p.tipo_neg in ("hard", "soft"))
    # La descripción normalizada del 871121 no tiene paréntesis (catálogo mini).
    p871121 = next(p for p in pares if p.codigo_cups == "871121" and p.label == 0)
    assert p871121.descripcion_cups_normalizada == "radiografia de torax"


def test_construir_pares_v3_subset_positivo_menciona_procedimiento():
    cat = _mini_catalogo()
    pares = construir_pares_v3(cat, ["890201"], n_positivos=4, frac_subset=0.5, semilla=1)
    sub = [p for p in pares if p.label == 0 and p.tipo_positivo == "subset"]
    assert len(sub) >= 1
    # El subset menciona el procedimiento (consulta de primera vez...).
    assert all("consulta de primera vez" in p.texto_clinico.lower() for p in sub)
