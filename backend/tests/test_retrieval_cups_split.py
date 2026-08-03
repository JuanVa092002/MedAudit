"""Tests del grouped split por CUPS y auditoría de honestidad (Fase 3)."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from app.ml.retrieval_cups.generacion import EjemploRetrieval
from app.ml.retrieval_cups.split import (
    IndicesSplit,
    auditar,
    cargar_indices,
    dedup_semantico_cross_split,
    guardar_auditoria,
    guardar_indices,
    marcar_cups_visto_en_train,
    particionar_por_cups,
)


def _ejemplos(codigos: list[str], n_por_codigo: int = 4) -> list[EjemploRetrieval]:
    """Crea ejemplos sintéticos: n_por_codigo redacciones por código."""
    out: list[EjemploRetrieval] = []
    for cod in codigos:
        for i in range(n_por_codigo):
            out.append(
                EjemploRetrieval(
                    id=f"{cod}-{i}",
                    query=f"texto {cod} variante {i}",
                    codigo_cups=cod,
                    grupo_cups=cod[:2],
                    descripcion_oficial=f"DESC {cod}",
                    metadatos={},
                    dificultad="easy",
                    fuente="test",
                )
            )
    return out


def test_particionar_test_b_no_comparte_cups_con_train():
    codigos = [f"{g:02d}{i:04d}" for g in range(10) for i in range(1)]  # 10 códigos
    ejemplos = _ejemplos(codigos, n_por_codigo=4)
    train, test_a, test_b, indices = particionar_por_cups(
        ejemplos, pct_test_b=0.2, pct_test_a_dentro=0.25, semilla=42
    )
    cups_train = {e.codigo_cups for e in train}
    cups_b = {e.codigo_cups for e in test_b}
    # TEST B retiene 20% de códigos → 2 códigos, ninguno en TRAIN.
    assert len(cups_b) == 2
    assert cups_train.isdisjoint(cups_b)
    # TEST A comparte códigos con TRAIN (seen-CUPS).
    cups_a = {e.codigo_cups for e in test_a}
    assert cups_a <= cups_train


def test_particionar_es_determinista():
    codigos = [f"{g:02d}0001" for g in range(20)]
    ejemplos = _ejemplos(codigos, n_por_codigo=3)
    t1, a1, b1, i1 = particionar_por_cups(ejemplos, semilla=7)
    t2, a2, b2, i2 = particionar_por_cups(ejemplos, semilla=7)
    assert [e.id for e in t1] == [e.id for e in t2]
    assert i1.cups_test_b == i2.cups_test_b


def test_dedup_semantico_elimina_duplicados_exactos():
    train = _ejemplos(["890201"], n_por_codigo=2)
    # Un test idéntico a un train → eliminado; otro distinto → conservado.
    test = [
        EjemploRetrieval(id="t1", query="texto 890201 variante 0", codigo_cups="890201",
                        grupo_cups="89", descripcion_oficial="", metadatos={},
                        dificultad="easy", fuente="test"),
        EjemploRetrieval(id="t2", query="otra cosa totalmente distinta", codigo_cups="890201",
                        grupo_cups="89", descripcion_oficial="", metadatos={},
                        dificultad="easy", fuente="test"),
    ]
    out = dedup_semantico_cross_split(test, train, umbral=0.9)
    ids = {e.id for e in out}
    assert "t1" not in ids
    assert "t2" in ids


def test_dedup_semantico_con_encoder_falso():
    # Encoder trivial: vector de 1 dim basado en hash del texto.
    def enc(texto: str) -> list[float]:
        # One-hot por longitud: textos de igual longitud → cos=1; distinta → cos=0.
        v = [0.0] * 200
        v[min(len(texto), 199)] = 1.0
        return v
    train = [EjemploRetrieval(id="tr", query="x" * 10, codigo_cups="A",
            grupo_cups="A", descripcion_oficial="", metadatos={},
            dificultad="easy", fuente="test")]
    test = [
        EjemploRetrieval(id="s1", query="x" * 10, codigo_cups="A",  # idéntico → cos=1
                grupo_cups="A", descripcion_oficial="", metadatos={},
                dificultad="easy", fuente="test"),
        EjemploRetrieval(id="s2", query="x" * 100, codigo_cups="A",  # cos != 1
                grupo_cups="A", descripcion_oficial="", metadatos={},
                dificultad="easy", fuente="test"),
    ]
    out = dedup_semantico_cross_split(test, train, umbral=0.9, encoder=enc)
    ids = {e.id for e in out}
    assert "s1" not in ids
    assert "s2" in ids


def test_marcar_cups_visto_en_train():
    ejemplos = _ejemplos(["890201", "890202"], n_por_codigo=1)
    out = marcar_cups_visto_en_train(ejemplos, cups_train={"890201"})
    por_cod = {e.codigo_cups: e.cups_visto_en_train for e in out}
    assert por_cod["890201"] is True
    assert por_cod["890202"] is False


def test_auditar_reporta_leakage_cero_en_split_correcto():
    codigos = [f"{g:02d}0001" for g in range(20)]
    ejemplos = _ejemplos(codigos, n_por_codigo=4)
    train, test_a, test_b, _ = particionar_por_cups(ejemplos, semilla=1)
    aud = auditar(train, test_a, test_b)
    assert aud.cups_compartidos_train_test_b == 0
    assert aud.cups_test_b_no_en_train == len({e.codigo_cups for e in test_b})
    assert aud.cups_test_a_no_en_train == 0  # seen-CUPS


def test_auditar_detecta_inter_textos_si_los_hay():
    train = [EjemploRetrieval(id="1", query="mismo texto", codigo_cups="A",
            grupo_cups="A", descripcion_oficial="", metadatos={},
            dificultad="easy", fuente="t")]
    test_a = [EjemploRetrieval(id="2", query="mismo texto", codigo_cups="A",
            grupo_cups="A", descripcion_oficial="", metadatos={},
            dificultad="easy", fuente="t")]
    aud = auditar(train, test_a, [])
    assert aud.inter_train_test_a == 1


def test_guardar_y_cargar_indices(tmp_path):
    codigos = [f"{g:02d}0001" for g in range(10)]
    ejemplos = _ejemplos(codigos, n_por_codigo=2)
    _, _, _, indices = particionar_por_cups(ejemplos, semilla=3)
    ruta = tmp_path / "indices.json"
    guardar_indices(indices, ruta)
    cargado = cargar_indices(ruta)
    assert cargado is not None
    assert cargado.cups_test_b == indices.cups_test_b
    assert cargado.train_ids == indices.train_ids


def test_guardar_auditoria(tmp_path):
    aud = auditar([], [], [])
    ruta = tmp_path / "auditoria.json"
    guardar_auditoria(aud, ruta)
    import json
    d = json.loads(ruta.read_text(encoding="utf-8"))
    assert d["n_total"] == 0
