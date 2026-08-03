"""Tests para ``dataset_definitivo.py`` (Fase P8c).

Verifica que el generador produce las 11 familias, las etiquetas correctas
(0/1), los atributos se registran, y los negativos no se solapan con el
ancla.
"""

from __future__ import annotations

from collections import Counter

from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups
from app.ml.retrieval_cups.dataset_definitivo import construir_dataset_definitivo
from app.ml.retrieval_cups.familias import (
    FamiliaMatch,
    FamiliaMismatch,
    TODAS_FAMILIAS_MISMATCH,
    TODAS_FAMILIAS_MATCH,
)


def _catalogo():
    return CatalogoCups(codigos=[
        CodigoCups(codigo="011302", descripcion="BIOPSIA ABIERTA (CRANEOTOMIA) DE CEREBRO",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
        CodigoCups(codigo="010100", descripcion="PUNCION CISTERNAL SOD",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
        CodigoCups(codigo="011300", descripcion="BIOPSIA DE CEREBRO SOD",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
        CodigoCups(codigo="012100", descripcion="OTRO PROCEDIMIENTO DE CEREBRO",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
        CodigoCups(codigo="999999", descripcion="RADIOGRAFIA DE TORAX",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
    ])


def test_genera_todas_las_familias_match_y_mismatch():
    cat = _catalogo()
    pares = construir_dataset_definitivo(cat, ["011302", "010100", "011300", "999999"], semilla=1)
    familias = {p.familia for p in pares}
    # Las familias de atributo sólo aparecen si el ancla tiene atributo (011302 sí).
    for f in TODAS_FAMILIAS_MISMATCH:
        # mismatch_combinado_vs_simple es condicional; las demás siempre presentes
        # si hay negativos disponibles.
        if f == "mismatch_combinado_vs_simple":
            continue
        assert f in familias, f"falta familia mismatch {f}"
    for f in TODAS_FAMILIAS_MATCH:
        if f in ("match_atributo_no_contradicado", "match_atributo_coincidente"):
            continue  # condicional a tener atributos
        assert f in familias, f"falta familia match {f}"


def test_etiquetas_correctas_por_familia():
    cat = _catalogo()
    pares = construir_dataset_definitivo(cat, ["011302", "011300"], semilla=1)
    por_fam = {}
    for p in pares:
        por_fam.setdefault(p.familia, []).append(p.label)
    # Todas las MATCH deben ser label 0; todas las MISMATCH label 1.
    for f in TODAS_FAMILIAS_MATCH:
        for lab in por_fam.get(f, []):
            assert lab == 0, f"{f} debería ser 0"
    for f in TODAS_FAMILIAS_MISMATCH:
        for lab in por_fam.get(f, []):
            assert lab == 1, f"{f} debería ser 1"


def test_atributo_contradictorio_registra_dim_y_opuesto():
    cat = _catalogo()
    pares = construir_dataset_definitivo(cat, ["011302"], semilla=1)
    contra = [p for p in pares if p.familia == FamiliaMismatch.ATRIBUTO_CONTRADICTORIO.value]
    assert len(contra) == 1
    p = contra[0]
    assert p.atributo_dim == "via_quirurgica"
    assert p.atributo_valor_cups == "ABIERTA"
    assert p.atributo_valor_texto == "LAPAROSCOPICA"
    assert p.label == 1


def test_match_atributo_no_contradicado_es_label_0():
    cat = _catalogo()
    pares = construir_dataset_definitivo(cat, ["011302"], semilla=1)
    nc = [p for p in pares if p.familia == FamiliaMatch.ATRIBUTO_NO_CONTRADICHO.value]
    assert len(nc) == 1
    assert nc[0].label == 0
    assert nc[0].atributo_valor_cups == "ABIERTA"
    assert nc[0].atributo_valor_texto == ""  # el texto no menciona la vía


def test_negativos_no_son_el_ancla():
    """Los negativos (soft/grupo/subgrupo) deben ser códigos != al ancla."""
    cat = _catalogo()
    pares = construir_dataset_definitivo(cat, ["011302", "010100", "011300", "999999"], semilla=1)
    for p in pares:
        if p.label == 1 and p.familia != FamiliaMismatch.ATRIBUTO_CONTRADICTORIO.value:
            # los negativos estructurales emparejan una desc distinta al ancla
            assert p.codigo_cups != p.codigo_positivo


def test_sin_atributos_no_genera_familias_de_atributo():
    cat = _catalogo()
    # 999999 no tiene atributos
    pares = construir_dataset_definitivo(cat, ["999999"], semilla=1)
    familias = {p.familia for p in pares}
    assert FamiliaMatch.ATRIBUTO_NO_CONTRADICHO.value not in familias
    assert FamiliaMatch.ATRIBUTO_COINCIDENTE.value not in familias
    assert FamiliaMismatch.ATRIBUTO_CONTRADICTORIO.value not in familias
