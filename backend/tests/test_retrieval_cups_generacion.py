"""Tests de negatives y generación sintética (Fase 2 del plan de retrieval).

Verifican que los hard/soft negatives sean deterministas, provengan de la
jerarquía CUPS correcta, y que la generación produzca ejemplos anclados al
CUPS correcto con dificultad y counterfactuals. No descargan corpus ni LLM.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups, limpiar_catalogo
from app.ml.retrieval_cups.generacion import (
    EjemploContrastivo,
    EjemploRetrieval,
    GeneradorDeterminista,
    GeneradorLLM,
    generar_dataset,
    generar_para_cups,
    generar_sanity,
)
from app.ml.retrieval_cups.negatives import (
    hard_negatives_grupo,
    hard_negatives_subgrupo,
    negativos_para_retrieval,
    seleccionar_negativos,
    soft_negatives,
)


def _mini_catalogo() -> CatalogoCups:
    filas = []
    # Grupo 89 (consultas) con 3 códigos, subgrupos 890/891
    for cod, desc, sub in [
        ("890201", "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL", "890"),
        ("890301", "CONSULTA DE CONTROL POR MEDICINA GENERAL", "890"),
        ("891001", "CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA", "891"),
    ]:
        filas.append({
            "codigo": cod, "descripcion": desc,
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
            "dx_requerido": "1", "sexo": "S", "ambito": "Z",
            "estancia": "Z", "cobertura": "Z",
        })
    # Grupo 87 (otro) para soft negatives
    filas.append({
        "codigo": "871111", "descripcion": "RADIOGRAFIA DE REJA COSTAL",
        "habilitado": "SECCION 00 PROCEDIMIENTOS QUIRURGICOS",
        "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
        "dx_requerido": "1", "sexo": "S", "ambito": "Z",
        "estancia": "Z", "cobertura": "Z",
    })
    return limpiar_catalogo(filas)


def test_hard_negatives_grupo_son_del_mismo_grupo():
    cat = _mini_catalogo()
    rng = random.Random(0)
    vecinos = hard_negatives_grupo(cat, "890201", k=2, rng=rng)
    assert set(vecinos) <= {"890301", "891001"}  # mismo grupo 89
    assert "890201" not in vecinos
    assert "871111" not in vecinos  # grupo 87, no es hard


def test_hard_negatives_subgrupo_mas_fino_que_grupo():
    cat = _mini_catalogo()
    rng = random.Random(0)
    sub = hard_negatives_subgrupo(cat, "890201", k=2, rng=rng)
    # subgrupo 890 → solo 890301 comparte subgrupo
    assert "890301" in sub
    assert "891001" not in sub  # subgrupo 891 distinto


def test_soft_negatives_no_comparten_grupo():
    cat = _mini_catalogo()
    rng = random.Random(0)
    soft = soft_negatives(cat, "890201", k=2, rng=rng)
    ancla = cat.obtener("890201")
    for s in soft:
        assert cat.obtener(s).grupo != ancla.grupo
    assert "871111" in soft


def test_seleccionar_negativos_es_determinista_con_semilla():
    cat = _mini_catalogo()
    n1 = seleccionar_negativos(cat, "890201", rng=random.Random(7))
    n2 = seleccionar_negativos(cat, "890201", rng=random.Random(7))
    assert n1.hard_grupo == n2.hard_grupo
    assert n1.hard_subgrupo == n2.hard_subgrupo
    assert n1.soft == n2.soft


def test_negativos_para_retrieval_llena_hard_con_subgrupo_y_grupo():
    cat = _mini_catalogo()
    rng = random.Random(0)
    neg = negativos_para_retrieval(cat, "890201", n_hard=2, n_soft=1, rng=rng)
    assert len(neg.todos()) == 3  # 2 hard + 1 soft
    # No duplicados
    todos = neg.todos()
    assert len(todos) == len(set(todos))


def test_generador_determinista_produce_texto_por_dificultad():
    cat = _mini_catalogo()
    codigo = cat.obtener("890201")
    g = GeneradorDeterminista()
    rng = random.Random(1)
    easy = g.generar(codigo, "easy", [], rng)
    medium = g.generar(codigo, "medium", [], rng)
    hard = g.generar(codigo, "hard", [], rng)
    assert easy and medium and hard
    assert "consulta de primera vez" in easy.lower()
    # medium añade contexto clínico (motivo o paciente) y es más largo que easy.
    assert len(medium) > len(easy)
    assert any(m in medium.lower() for m in ("paciente", "fiebre", "sospecha", "solicita", "programa"))
    assert len(medium) > len(easy)


def test_generador_llm_sin_cliente_lanza():
    g = GeneradorLLM()
    cat = _mini_catalogo()
    codigo = cat.obtener("890201")
    with pytest.raises(NotImplementedError):
        g.generar(codigo, "easy", [], random.Random(0))


def test_generar_para_cups_ancla_codigo_correcto():
    cat = _mini_catalogo()
    codigo = cat.obtener("890201")
    rng = random.Random(42)
    ejemplos, contrastivos = generar_para_cups(
        cat, codigo, generador=GeneradorDeterminista(), plantillas=[], rng=rng,
    )
    # 4 redacciones (1 easy + 2 medium + 1 hard) + 1 counterfactual = 5
    assert len(ejemplos) >= 4
    cf = [e for e in ejemplos if e.metadatos.get("tipo") == "counterfactual"]
    assert len(cf) == 1
    # Todos los no-counterfactual anclan al CUPS original
    for e in ejemplos:
        if e.metadatos.get("tipo") != "counterfactual":
            assert e.codigo_cups == "890201"
    # El counterfactual ancla a un vecino
    assert cf[0].codigo_cups != "890201"
    assert cat.existe(cf[0].codigo_cups)
    # Contrastivos: uno por cada no-counterfactual
    assert len(contrastivos) == len(ejemplos) - 1
    for c in contrastivos:
        assert c.positivo == "890201"
        assert len(c.hard_negatives) > 0


def test_generar_dataset_determinista_con_limite():
    cat = _mini_catalogo()
    ejemplos, contrastivos = generar_dataset(cat, semilla=42, limite_codigos=2)
    # 2 códigos × (4 redacciones + 1 cf) = 10 ejemplos
    assert len(ejemplos) == 10
    # Reproducible
    ejemplos2, _ = generar_dataset(cat, semilla=42, limite_codigos=2)
    assert [e.query for e in ejemplos] == [e.query for e in ejemplos2]


def test_generar_sanity_ancla_descripcion_oficial():
    cat = _mini_catalogo()
    sanity = generar_sanity(cat)
    assert len(sanity) == cat.n_total
    for s in sanity:
        assert s.query == s.descripcion_oficial
        assert s.fuente == "sanity"
        assert s.dificultad == "sanity"


def test_guardar_y_cargar_jsonl(tmp_path):
    from app.ml.retrieval_cups.generacion import (
        cargar_jsonl_contrastivo, cargar_jsonl_retrieval, guardar_jsonl,
    )
    cat = _mini_catalogo()
    ejemplos, contrastivos = generar_dataset(cat, semilla=1, limite_codigos=1)
    r_e = tmp_path / "e.jsonl"
    r_c = tmp_path / "c.jsonl"
    guardar_jsonl(ejemplos, r_e)
    guardar_jsonl(contrastivos, r_c)
    cargados_e = cargar_jsonl_retrieval(r_e)
    cargados_c = cargar_jsonl_contrastivo(r_c)
    assert len(cargados_e) == len(ejemplos)
    assert len(cargados_c) == len(contrastivos)
    assert cargados_e[0].codigo_cups == ejemplos[0].codigo_cups
