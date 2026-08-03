"""Tests del análisis categorizado de errores v3 (Fase P5d)."""

from __future__ import annotations

from app.ml.retrieval_cups.analisis_errores import (
    analizar_errores,
    calcular_metricas_sobre,
    categorizar_fp,
    categorizar_fn,
    es_granularidad_ambigua,
    filtrar_granularidad_ambigua,
)
from app.ml.retrieval_cups.catalogo import limpiar_catalogo


def _catalogo():
    return limpiar_catalogo([
        {"codigo": "871111", "descripcion": "RADIOGRAFIA DE REJA COSTAL",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "871121", "descripcion": "RADIOGRAFIA DE TORAX",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "890201", "descripcion": "CONSULTA DE PRIMERA VEZ",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
    ])


def _catalogo_granular():
    return limpiar_catalogo([
        {"codigo": "030215", "descripcion": "EXPLORACION Y DESCOMPRESION DEL CANAL RAQUIDEO Y RAICES",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "030224", "descripcion": "EXPLORACION Y DESCOMPRESION DEL CANAL RAQUIDEO Y RAICES",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
    ])


def test_categorizar_fn_relacionado_no_granular():
    cat = _catalogo()
    d = {"texto_clinico": "se solicita radiografia de torax",
          "descripcion_cups": "RADIOGRAFIA DE REJA COSTAL",
          "codigo_positivo": "871121", "codigo_cups": "871111",
          "label": 1, "pred": 0, "dificultad": "paraphrase"}
    # Mismo grupo 87 pero descripciones distintas → relacionado (no granular).
    assert categorizar_fn(d, cat) == "procedimiento_relacionado"


def test_categorizar_fn_granularidad_subtipo_general():
    cat = _catalogo_granular()
    d = {"texto_clinico": "exploracion y descompresion del canal raquideo",
          "descripcion_cups": "EXPLORACION Y DESCOMPRESION DEL CANAL RAQUIDEO Y RAICES",
          "codigo_positivo": "030215", "codigo_cups": "030224",
          "label": 1, "pred": 0, "dificultad": "paraphrase"}
    assert categorizar_fn(d, cat) == "granularidad_subtipo_general"
    assert es_granularidad_ambigua(d, cat) is True


def test_granularidad_por_subconjunto_subtipo_general():
    # 694101 "HISTERORRAFIA POR LAPAROTOMIA" vs 694103 "HISTERORRAFIA":
    # la general es subconjunto de la específica.
    cat = limpiar_catalogo([
        {"codigo": "694101", "descripcion": "HISTERORRAFIA POR LAPAROTOMIA",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "694103", "descripcion": "HISTERORRAFIA",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
    ])
    d = {"texto_clinico": "se realiza histerorrafia por laparotomia",
          "descripcion_cups": "HISTERORRAFIA",
          "codigo_positivo": "694101", "codigo_cups": "694103",
          "label": 1, "pred": 0, "dificultad": "paraphrase"}
    assert es_granularidad_ambigua(d, cat) is True
    assert categorizar_fn(d, cat) == "granularidad_subtipo_general"


def test_granularidad_por_prefijo_enfoque_quirurgico():
    # 805109 vs 805101: mismo procedimiento base, difieren en vía (posterior
    # abierta vs anterior). Prefijo común largo, diferencia en últimos tokens.
    cat = limpiar_catalogo([
        {"codigo": "805109", "descripcion": "ESCISION DE DISCO INTERVERTEBRAL EN SEGMENTO CERVICAL VIA POSTERIOR ABIERTA",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
        {"codigo": "805101", "descripcion": "ESCISION DE DISCO INTERVERTEBRAL EN SEGMENTO CERVICAL VIA ANTERIOR",
         "habilitado": "S", "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
         "dx_requerido": "1", "sexo": "S", "ambito": "Z", "estancia": "Z", "cobertura": "Z"},
    ])
    d = {"texto_clinico": "escision de disco intervertebral en segmento cervical",
          "descripcion_cups": "ESCISION DE DISCO INTERVERTEBRAL EN SEGMENTO CERVICAL VIA ANTERIOR",
          "codigo_positivo": "805109", "codigo_cups": "805101",
          "label": 1, "pred": 0, "dificultad": "paraphrase"}
    assert es_granularidad_ambigua(d, cat) is True
    assert categorizar_fn(d, cat) == "granularidad_subtipo_general"


def test_no_es_granularidad_si_procedimientos_distintos():
    cat = _catalogo()
    # Radiografía de tórax vs reja costal: procedimientos distintos, no granularidad.
    d = {"texto_clinico": "radiografia de torax",
          "descripcion_cups": "RADIOGRAFIA DE REJA COSTAL",
          "codigo_positivo": "871121", "codigo_cups": "871111",
          "label": 1, "pred": 0, "dificultad": "paraphrase"}
    assert es_granularidad_ambigua(d, cat) is False
    assert categorizar_fn(d, cat) == "procedimiento_relacionado"


def test_categorizar_fp_ruido_administrativo():
    d = {"texto_clinico": "se solicita radiografia de torax",
          "descripcion_cups": "RADIOGRAFIA DE TORAX (P.A. O A.P Y LATERAL)",
          "codigo_positivo": "871121", "codigo_cups": "871121",
          "label": 0, "pred": 1, "dificultad": "paraphrase"}
    assert categorizar_fp(d) == "ruido_administrativo"


def test_categorizar_fp_paraphrase_sin_ruido():
    d = {"texto_clinico": "Paciente con dolor, se solicita radiografia de torax",
          "descripcion_cups": "RADIOGRAFIA DE TORAX",
          "codigo_positivo": "871121", "codigo_cups": "871121",
          "label": 0, "pred": 1, "dificultad": "adversarial"}
    cat = categorizar_fp(d)
    assert cat in ("paraphrase", "contexto")


def test_analizar_errores_cuenta_y_marca_granularidad():
    cat = _catalogo_granular()
    detalles = [
        # FN granular (030215 vs 030224, idénticas)
        {"texto_clinico": "exploracion del canal raquideo",
         "descripcion_cups": "EXPLORACION Y DESCOMPRESION DEL CANAL RAQUIDEO Y RAICES",
         "codigo_positivo": "030215", "codigo_cups": "030224", "label": 1, "pred": 0,
         "dificultad": "paraphrase"},
        # FP ruido
        {"texto_clinico": "radiografia de torax",
         "descripcion_cups": "RADIOGRAFIA DE TORAX (P.A.)",
         "codigo_positivo": "871121", "codigo_cups": "871121", "label": 0, "pred": 1,
         "dificultad": "paraphrase"},
    ]
    res = analizar_errores(detalles, cat, n_ejemplos=2)
    assert res["n_fn"] == 1
    assert res["n_fp"] == 1
    assert res["fn"].get("granularidad_subtipo_general", 0) == 1
    assert res["fp"].get("ruido_administrativo", 0) == 1
    assert res["n_granularidad_ambigua"] == 1


def test_filtrar_y_metricas_excluyendo_granularidad():
    cat = _catalogo_granular()
    detalles = [
        # par granular ambiguo (FN)
        {"texto_clinico": "exploracion del canal raquideo",
         "descripcion_cups": "EXPLORACION Y DESCOMPRESION DEL CANAL RAQUIDEO Y RAICES",
         "codigo_positivo": "030215", "codigo_cups": "030224", "label": 1, "pred": 0,
         "dificultad": "paraphrase"},
        # acierto
        {"texto_clinico": "radiografia de torax",
         "descripcion_cups": "RADIOGRAFIA DE TORAX",
         "codigo_positivo": "871121", "codigo_cups": "871121", "label": 0, "pred": 0,
         "dificultad": "paraphrase"},
    ]
    filtrados = filtrar_granularidad_ambigua(detalles, cat)
    assert len(filtrados) == 1  # se quitó el par granular
    m = calcular_metricas_sobre(filtrados)
    assert m["n"] == 1
    assert m["accuracy"] == 1.0  # el único restante es acierto
    # Métrica global (sin filtrar) tiene el FN.
    m_global = calcular_metricas_sobre(detalles)
    assert m_global["fn"] == 1
    assert m_global["accuracy"] == 0.5
