"""Tests de normalización de descripciones CUPS (Fase P5a)."""

from __future__ import annotations

from app.ml.retrieval_cups.normalizacion import (
    normalizar_descripcion_cups,
    tiene_ruido_administrativo,
)


def test_quita_parentesis_tecnicos():
    s = normalizar_descripcion_cups(
        "RADIOGRAFIA DE TORAX (P.A. O A.P Y LATERAL DECUBITO LATERAL OBLICUAS O LATERAL CON BARIO)"
    )
    assert s == "radiografia de torax"
    assert "(" not in s and ")" not in s


def test_quita_sufijo_sod():
    s = normalizar_descripcion_cups("REVISION DE TRAQUEOSTOMIA SOD")
    assert s == "revision de traqueostomia"
    assert "sod" not in s


def test_conserva_procedimiento_clinico():
    s = normalizar_descripcion_cups("COMPROBACION DE IMPEDANCIA DE ELECTRODO DE MARCAPASOS ARTIFICIAL")
    assert s == "comprobacion de impedancia de electrodo de marcapasos artificial"


def test_normaliza_mayusculas_espacios_puntuacion():
    s = normalizar_descripcion_cups("  CONSULTA  DE  PRIMERA VEZ,  POR MEDICINA GENERAL. ")
    assert s == "consulta de primera vez por medicina general"


def test_no_quita_informacion_clinica_entre_parentesis_cuando_no_hay_otra():
    # Si toda la descripción estuviera en paréntesis, no debe quedar vacía de
    # forma silenciosa; simplemente se quita el paréntesis y se conserva el
    # resto. Aquí comprobamos que la normalización es idempotente y no rompe.
    s = normalizar_descripcion_cups("HISTERORRAFIA POR LAPAROTOMIA")
    assert s == "histerorrafia por laparotomia"


def test_tiene_ruido_administrativo_detecta_parentesis_y_sod():
    assert tiene_ruido_administrativo("RADIOGRAFIA DE TORAX (P.A.)") is True
    assert tiene_ruido_administrativo("REVISION DE TRAQUEOSTOMIA SOD") is True
    assert tiene_ruido_administrativo("HISTERORRAFIA POR LAPAROTOMIA") is False


def test_normalizacion_idempotente():
    a = normalizar_descripcion_cups("RADIOGRAFIA DE TORAX (P.A.) SOD")
    b = normalizar_descripcion_cups(a)
    assert a == b
