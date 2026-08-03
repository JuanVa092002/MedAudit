"""Tests del conjunto adversarial sintético (Fase P4d)."""

from __future__ import annotations

from app.ml.retrieval_cups.adversarial import construir_adversarial
from app.ml.retrieval_cups.catalogo import limpiar_catalogo


def _catalogo_con_adversariales():
    """Catálogo con los códigos referenciados por el set adversarial."""
    codigos = [
        ("871111", "RADIOGRAFIA DE REJA COSTAL"),
        ("871121", "RADIOGRAFIA DE TORAX"),
        ("890201", "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL"),
        ("890301", "CONSULTA DE CONTROL O DE SEGUIMIENTO POR MEDICINA GENERAL"),
        ("875101", "ANGIOGRAFIA ESPINAL"),
        ("878101", "ARTERIOGRAFIA PERIFERICA DE UNA EXTREMIDAD SUPERIOR"),
        ("883101", "RESONANCIA NUCLEAR MAGNETICA DE CEREBRO"),
        ("882101", "DOPPLER TRANSCRANEAL"),
        ("890101", "ATENCION [VISITA] DOMICILIARIA POR MEDICINA GENERAL"),
        ("874201", "CISTERNOGRAFIA"),
        ("872101", "RADIOGRAFIA DE TRANSITO INTESTINAL CONVENCIONAL"),
        ("872201", "AORTOGRAMA ABDOMINAL POR CATETERISMO BRAQUIAL RETROGRADO"),
        ("881431", "ULTRASONOGRAFIA OBSTETRICA TRANSABDOMINAL"),
        ("881332", "ULTRASONOGRAFIA DE VIAS URINARIAS (RINONES VEJIGA Y PROSTATA TRANSABDOMINAL)"),
        ("471100", "APENDICECTOMIA SOD"),
        ("512101", "COLECISTECTOMIA VIA ABIERTA"),
        ("512104", "COLECISTECTOMIA VIA LAPAROSCOPICA"),
    ]
    return limpiar_catalogo([
        {"codigo": cod, "descripcion": desc, "habilitado": "S", "quirurgico": "AP",
         "cant_min": "S", "cant_max": "1", "dx_requerido": "1", "sexo": "S",
         "ambito": "Z", "estancia": "Z", "cobertura": "Z"}
        for cod, desc in codigos
    ])


def test_adversarial_tiene_pares_coincidentes_y_no():
    cat = _catalogo_con_adversariales()
    pares = construir_adversarial(cat)
    assert len(pares) >= 30
    labels = [p.label for p in pares]
    # Hay ambos: coinciden (0) y no coinciden (1).
    assert labels.count(0) > 0
    assert labels.count(1) > 0


def test_adversarial_mismo_texto_distinto_label_fuerza_decision_semantica():
    """Para cada familia, el mismo texto clínico aparece emparejado con
    dos CUPS distintos (uno correcto=0, otro incorrecto=1). El modelo debe
    decidir por semántica, no por el texto."""
    cat = _catalogo_con_adversariales()
    pares = construir_adversarial(cat)
    # Agrupar por texto_clinico.
    from collections import defaultdict
    por_texto = defaultdict(list)
    for p in pares:
        por_texto[p.texto_clinico].append(p)
    # Al menos un texto aparece con ambos labels.
    hay_ambos = any(
        {p.label for p in grupo} == {0, 1}
        for grupo in por_texto.values()
    )
    assert hay_ambos


def test_adversarial_tiene_descripcion_normalizada():
    cat = _catalogo_con_adversariales()
    pares = construir_adversarial(cat)
    assert all(p.descripcion_cups_normalizada for p in pares)
    # El paréntesis de 881332 se elimina al normalizar.
    p = next(p for p in pares if p.codigo_cups == "881332")
    assert "(" not in p.descripcion_cups_normalizada
    assert "ultrasonografia de vias urinarias" in p.descripcion_cups_normalizada


def test_adversarial_descripcion_resuelta_del_catalogo():
    cat = _catalogo_con_adversariales()
    pares = construir_adversarial(cat)
    # La descripcion_cups viene del catálogo (no hardcodeada).
    p = next(p for p in pares if p.codigo_cups == "871111")
    assert p.descripcion_cups == "RADIOGRAFIA DE REJA COSTAL"
    p2 = next(p for p in pares if p.codigo_cups == "871121")
    assert p2.descripcion_cups.startswith("RADIOGRAFIA DE TORAX")


def test_adversarial_dificultad_marcada():
    cat = _catalogo_con_adversariales()
    pares = construir_adversarial(cat)
    assert all(p.dificultad == "adversarial" for p in pares)
