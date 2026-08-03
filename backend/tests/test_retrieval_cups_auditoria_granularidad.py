"""Tests de la auditoría de granularidad (Fase P6a)."""

from __future__ import annotations

from app.ml.retrieval_cups.auditoria_granularidad import (
    GRANULARIDAD_TERMINOS,
    ParGranularidad,
    _base,
    es_granularidad_de_enfoque,
    encontrar_pares_granularidad,
    informe_granularidad,
)
from app.ml.retrieval_cups.catalogo import limpiar_catalogo


def _catalogo(codigos_descripciones):
    return limpiar_catalogo([
        {"codigo": cod, "descripcion": desc, "habilitado": "S", "quirurgico": "AP",
         "cant_min": "S", "cant_max": "1", "dx_requerido": "1", "sexo": "S",
         "ambito": "Z", "estancia": "Z", "cobertura": "Z"}
        for cod, desc in codigos_descripciones
    ])


def test_base_quita_terminos_de_granularidad():
    assert _base("ESCISION DE DISCO CERVICAL VIA POSTERIOR ABIERTA") == "ESCISION DE DISCO CERVICAL"
    assert _base("PANCREATECTOMIA TOTAL VIA LAPAROSCOPICA") == "PANCREATECTOMIA TOTAL"
    # Un target anatómico (TORAX) NO se quita.
    assert _base("RADIOGRAFIA DE TORAX") == "RADIOGRAFIA DE TORAX"


def test_encuentra_par_via_quirurgica():
    cat = _catalogo([
        ("805101", "ESCISION DE DISCO CERVICAL VIA ANTERIOR"),
        ("805109", "ESCISION DE DISCO CERVICAL VIA POSTERIOR ABIERTA"),
    ])
    pares = encontrar_pares_granularidad(cat)
    assert len(pares) == 1
    p = pares[0]
    assert p.categoria == "via_quirurgica"
    assert set(p.terminos_diff) == {"ANTERIOR", "POSTERIOR", "ABIERTA"}
    assert p.codigo_a in {"805101", "805109"} and p.codigo_b in {"805101", "805109"}


def test_encuentra_par_subtipo_general():
    cat = _catalogo([
        ("694101", "HISTERORRAFIA POR LAPAROTOMIA"),
        ("694103", "HISTERORRAFIA"),
    ])
    pares = encontrar_pares_granularidad(cat)
    assert len(pares) == 1
    assert pares[0].categoria == "subtipo_general"


def test_no_es_candidato_si_difieren_en_target_anatomico():
    # Radiografía de tórax vs reja costal: targets anatómicos distintos → no
    # granularidad (son procedimientos distintos).
    cat = _catalogo([
        ("871121", "RADIOGRAFIA DE TORAX"),
        ("871111", "RADIOGRAFIA DE REJA COSTAL"),
    ])
    pares = encontrar_pares_granularidad(cat)
    assert len(pares) == 0


def test_no_es_candidato_si_diff_incluye_termino_clinico():
    # Diferencia en "DISCO" (término clínico, no granularidad) → no candidato.
    cat = _catalogo([
        ("805101", "ESCISION DE DISCO CERVICAL VIA ANTERIOR"),
        ("806101", "ESCISION DE VERTEBRA CERVICAL VIA ANTERIOR"),
    ])
    pares = encontrar_pares_granularidad(cat)
    assert len(pares) == 0


def test_lateralidad_como_categoria():
    cat = _catalogo([
        ("878101", "ARTERIOGRAFIA PERIFERICA DE EXTREMIDAD SUPERIOR DERECHA"),
        ("878102", "ARTERIOGRAFIA PERIFERICA DE EXTREMIDAD SUPERIOR IZQUIERDA"),
    ])
    pares = encontrar_pares_granularidad(cat)
    assert len(pares) == 1
    assert pares[0].categoria == "lateralidad"


def test_es_granularidad_de_enfoque_para_metrica():
    cat = _catalogo([
        ("805101", "ESCISION DE DISCO CERVICAL VIA ANTERIOR"),
        ("805109", "ESCISION DE DISCO CERVICAL VIA POSTERIOR ABIERTA"),
    ])
    d = {"codigo_positivo": "805109", "codigo_cups": "805101"}
    assert es_granularidad_de_enfoque(d, cat) is True
    # Procedimientos distintos → False.
    d2 = {"codigo_positivo": "871121", "codigo_cups": "871111"}
    assert es_granularidad_de_enfoque(d2, cat) is False


def test_informe_estructura():
    cat = _catalogo([
        ("805101", "ESCISION DE DISCO CERVICAL VIA ANTERIOR"),
        ("805109", "ESCISION DE DISCO CERVICAL VIA POSTERIOR ABIERTA"),
        ("694101", "HISTERORRAFIA POR LAPAROTOMIA"),
        ("694103", "HISTERORRAFIA"),
        ("871121", "RADIOGRAFIA DE TORAX"),  # no genera par
        ("X1", "CONSULTA PRIMERA VEZ"),
        ("X2", "CONSULTA PRIMERA VEZ"),  # duplicado_catalogo
    ])
    inf = informe_granularidad(cat)
    assert inf["total_cups"] == 7
    # 3 pares: vía (805101/805109), subtipo (694101/694103), duplicado (X1/X2).
    assert inf["pares_candidatos_granularidad"] == 3
    assert inf["codigos_afectados"] == 6
    assert "via_quirurgica" in inf["distribucion_por_categoria_principal"]
    assert "subtipo_general" in inf["distribucion_por_categoria_principal"]
    assert "duplicado_catalogo" in inf["distribucion_por_categoria_principal"]
    assert inf["n_grupos_con_granularidad"] == 3
