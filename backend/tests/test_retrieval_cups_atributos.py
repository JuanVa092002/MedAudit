"""Tests para ``atributos.py`` (Fase P8b)."""

from __future__ import annotations

from app.ml.retrieval_cups.atributos import (
    Atributo,
    Dimension,
    atributo_para_contradecir,
    base_sin_atributos,
    extraer_atributos,
    valor_opuesto,
)


def test_extraer_atributos_via():
    attrs = extraer_atributos("PANCREATECTOMIA TOTAL VIA ABIERTA")
    assert len(attrs) == 1
    assert attrs[0].dimension is Dimension.VIA
    assert attrs[0].valor == "ABIERTA"


def test_extraer_atributos_lateralidad():
    attrs = extraer_atributos("HEMICOLECTOMIA DERECHA SOD")
    assert len(attrs) == 1
    assert attrs[0].dimension is Dimension.LATERALIDAD
    assert attrs[0].valor == "DERECHA"


def test_extraer_atributos_abordaje():
    attrs = extraer_atributos("DRENAJE DE COLECCION ANTERIOR DE ORBITA")
    assert len(attrs) == 1
    assert attrs[0].dimension is Dimension.ABORDAJE
    assert attrs[0].valor == "ANTERIOR"


def test_extraer_atributos_modalidad():
    attrs = extraer_atributos("LEGRADO UTERINO GINECOLOGICO DIAGNOSTICO")
    assert len(attrs) == 1
    assert attrs[0].dimension is Dimension.MODALIDAD
    assert attrs[0].valor == "DIAGNOSTICA"


def test_extraer_atributos_multiples_dimensiones():
    # Vía + abordaje en la misma descripción.
    attrs = extraer_atributos("ESCISION DE DISCO CERVICAL VIA ANTERIOR ABIERTA")
    dims = {(a.dimension, a.valor) for a in attrs}
    assert (Dimension.VIA, "ABIERTA") in dims
    assert (Dimension.ABORDAJE, "ANTERIOR") in dims


def test_extraer_atributos_sin_atributos():
    assert extraer_atributos("PUNCION CISTERNAL") == []


def test_valor_opuesto():
    assert valor_opuesto("ABIERTA") == "LAPAROSCOPICA"
    assert valor_opuesto("LAPAROSCOPICA") == "ABIERTA"
    assert valor_opuesto("ANTERIOR") == "POSTERIOR"
    assert valor_opuesto("DERECHA") == "IZQUIERDA"
    assert valor_opuesto("BILATERAL") == "UNILATERAL"
    assert valor_opuesto("DIAGNOSTICA") == "TERAPEUTICA"


def test_base_sin_atributos_conserva_procedimiento():
    assert base_sin_atributos("PANCREATECTOMIA TOTAL VIA ABIERTA") == "pancreatectomia total"
    assert base_sin_atributos("HEMICOLECTOMIA DERECHA SOD") == "hemicolectomia"
    # Sin atributos: la base es la descripción normalizada.
    assert base_sin_atributos("PUNCION CISTERNAL") == "puncion cisternal"


def test_atributo_para_contradecir_elige_con_opuesto():
    a = atributo_para_contradecir("PANCREATECTOMIA TOTAL VIA ABIERTA")
    assert a is not None
    assert a.valor == "ABIERTA"
    assert valor_opuesto(a.valor) == "LAPAROSCOPICA"


def test_atributo_para_contradecir_none_si_no_hay():
    assert atributo_para_contradecir("PUNCION CISTERNAL") is None
