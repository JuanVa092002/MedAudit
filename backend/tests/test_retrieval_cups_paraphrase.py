"""Tests del generador de paráfrasis v2 (Fase P4b)."""

from __future__ import annotations

import random

from app.ml.retrieval_cups.paraphrase import (
    CONTEXTOS,
    MARCOS,
    generar_paraphrases_por_cups,
    paraphrase,
    _formas_procedimiento,
)


def test_formas_procedimiento_lowercase_y_sin_sod():
    f = _formas_procedimiento("PUNCION CISTERNAL SOD")
    assert "puncion cisternal sod" in f
    assert "puncion cisternal" in f  # sin SOD
    assert all(x == x.lower() for x in f)


def test_paraphrase_genera_n_distintas():
    out = paraphrase("RADIOGRAFIA DE TORAX", n=5, rng=random.Random(7))
    assert len(out) == 5
    assert len(set(out)) == 5  # todas distintas


def test_paraphrase_contiene_procedimiento_reconocible():
    out = paraphrase("RADIOGRAFIA DE TORAX", n=8, rng=random.Random(1))
    # Cada paráfrasis menciona "radiografia de torax" (la forma reconocible).
    assert all("radiografia de torax" in t for t in out)


def test_paraphrase_varia_marcos_verbales():
    out = paraphrase("CONSULTA DE PRIMERA VEZ", n=20, rng=random.Random(3))
    # Al menos 3 marcos verbales distintos aparecen.
    marcos_usados = sum(1 for m in MARCOS if any(m.format(p="consulta de primera vez") in o for o in out))
    assert marcos_usados >= 3


def test_paraphrase_incluye_contexto_clinico():
    out = paraphrase("RADIOGRAFIA DE TORAX", n=20, rng=random.Random(2))
    # Al menos un paráfrasis lleva contexto clínico (prefijo no vacío).
    assert any(not o.startswith(("Se ", "Pendiente ", "Programado ", "Paciente sometido ", "Procedimiento ")) for o in out)


def test_paraphrase_determinista_con_semilla():
    a = paraphrase("RADIOGRAFIA DE TORAX", n=5, rng=random.Random(99))
    b = paraphrase("RADIOGRAFIA DE TORAX", n=5, rng=random.Random(99))
    assert a == b


def test_generar_paraphrases_por_cups_devuelve_tripletas():
    out = generar_paraphrases_por_cups(
        [("871121", "RADIOGRAFIA DE TORAX"), ("890201", "CONSULTA DE PRIMERA VEZ")],
        n_por_cups=3, semilla=1,
    )
    assert len(out) == 6
    codigos = {c for c, _, _ in out}
    assert codigos == {"871121", "890201"}
    # Cada tríada tiene (codigo, descripcion_oficial, texto).
    for cod, desc, texto in out:
        assert cod and desc and texto
        assert isinstance(texto, str) and len(texto) > 0


def test_subset_positivo_es_acortamiento_con_contraccion():
    from app.ml.retrieval_cups.paraphrase import subset_positivo
    import random
    desc_norm = "comprobacion de impedancia de electrodo de marcapasos artificial"
    texto, tipo = subset_positivo(desc_norm, rng=random.Random(0))
    assert tipo == "subset"
    # El calificador final "artificial" se omite.
    assert "artificial" not in texto
    # Contracción "de el" → "del" (aquí no hay "de el", pero el procedimiento
    # sigue reconocible).
    assert "comprobacion de impedancia" in texto
    assert texto.startswith(("Se realiza", "Se solicita", "Se practica", "Se indica"))


def test_subset_positivo_aplica_contraccion_de_el_a_del():
    from app.ml.retrieval_cups.paraphrase import subset_positivo
    import random
    desc_norm = "radiografia de el torax"
    texto, _ = subset_positivo(desc_norm, rng=random.Random(0))
    assert "del torax" in texto
    assert "de el torax" not in texto
