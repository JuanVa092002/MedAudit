"""Tests rigurosos de detección de DIAGNOSTICO_NO_RELACIONADO.

Conjunto curado de pares diagnóstico (CIE-10) / procedimiento (CUPS) con
etiqueta esperada, de base clínica. Se exige rendimiento real (precisión,
recall y F1) sobre el clasificador de capa de conocimiento — sin depender de
pesos DL (los tests corren siempre, son deterministas y auditablemente
verificables).
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.ml.knowledge import (
    CIE10_CAPITULOS,
    CUPS_GRUPO_CAPITULOS,
    capitulo_cie10,
    grupo_cups,
)
from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier, get_classifier


@dataclass
class CasoRelacion:
    diagnostico: str
    procedimiento: str
    cie10: str | None
    cups: str | None
    relacionado: bool
    nota: str = ""


# Casos donde el diagnóstico SÍ justifica el procedimiento (no deben alertar).
CASOS_RELACIONADOS: list[CasoRelacion] = [
    CasoRelacion("Infarto agudo del miocardio", "Angioplastia coronaria", "I21", "391201",
                 True, "código CIE-10 + CUPS cardiovascular"),
    CasoRelacion("Diabetes mellitus tipo 2", "Hemoglobina glicosilada", "E11", None,
                 True, "endocrino/metabólico por texto"),
    CasoRelacion("Neumonia adquirida en la comunidad", "Radiografia de torax", "J18", "871111",
                 True, "respiratorio + radiografía de tórax"),
    CasoRelacion("Fractura de femur", "Reduccion abierta y fijacion interna de femur", "S72", None,
                 True, "osteomuscular por texto"),
    CasoRelacion("Apendicitis aguda", "Apendicectomia", "K35", None,
                 True, "digestivo por texto"),
    CasoRelacion("Catarata senil", "Facofragmentacion con lente intraocular", "H26", None,
                 True, "ocular por texto"),
    CasoRelacion("Insuficiencia renal cronica", "Hemodialisis", "N18", None,
                 True, "renal por texto"),
    CasoRelacion("Asma bronquial", "Nebulizacion con broncodilatador", "J45", None,
                 True, "respiratorio por texto"),
    CasoRelacion("Embarazo de termino", "Parto espontaneo vaginal", "O80", "739001",
                 True, "obstétrico"),
    CasoRelacion("Tumor maligno del pulmon", "TAC de torax", "C34", "930601",
                 True, "neoplasia + imagen de tórax"),
    CasoRelacion("Dolor abdominal", "Ecografia abdominal total", None, "881201",
                 True, "síntoma abdominal + ecografía (sin código CIE-10)"),
    CasoRelacion("Trastorno de ansiedad generalizada", "Interconsulta psiquiatria", "F41", "990601",
                 True, "salud mental"),
    CasoRelacion("Fractura de perone", "Reduccion cerrada de fractura de perone", "S82", None,
                 True, "traumatismo por texto"),
    CasoRelacion("Hipertension esencial", "Consulta de control por especialista", "I10", "890301",
                 True, "consulta genérica: nunca debe alertar"),
    CasoRelacion("Diabetes mellitus tipo 2", "Consulta de primera vez medicina general", "E11", "890201",
                 True, "consulta genérica: nunca debe alertar"),
]

# Casos donde el diagnóstico NO justifica el procedimiento (deben alertar).
CASOS_NO_RELACIONADOS: list[CasoRelacion] = [
    CasoRelacion("Lumbago no especificado", "Ecografia obstetrica", "M54", "881332",
                 False, "osteomuscular vs obstétrico"),
    CasoRelacion("Caries dental", "Hemodialisis", "K02", None,
                 False, "odontológico vs renal"),
    CasoRelacion("Miopia", "Cesarea baja", "H52", None,
                 False, "ocular vs obstétrico"),
    CasoRelacion("Otitis media aguda", "Artroplastia total de cadera", "H66", None,
                 False, "auditivo vs osteomuscular"),
    CasoRelacion("Amigdalitis aguda", "Parto vaginal", "J03", None,
                 False, "respiratorio vs obstétrico"),
    CasoRelacion("Conjuntivitis viral", "Colectomia total", "B30", None,
                 False, "infeccioso/ocular vs digestivo"),
    CasoRelacion("Catarata senil", "Angioplastia coronaria", "H26", "391201",
                 False, "error de codificación: catarata con CUPS cardiovascular"),
    CasoRelacion("Dermatitis atopica", "Cateterismo cardiaco", "L20", None,
                 False, "piel vs cardiovascular"),
    CasoRelacion("Hernia inguinal", "Biopsia de prostata", "K40", None,
                 False, "digestivo vs genitourinario"),
    CasoRelacion("Diabetes mellitus tipo 2", "Apendicectomia", "E11", None,
                 False, "endocrino vs digestivo"),
    CasoRelacion("Gastroenteritis aguda", "Fotocoagulacion retinal", "A09", None,
                 False, "digestivo vs ocular"),
    CasoRelacion("Epilepsia", "Limpieza dental", "G40", None,
                 False, "nervioso vs odontológico"),
    CasoRelacion("Rinofaringitis aguda", "Apendicectomia", None, None,
                 False, "respiratorio vs digestivo (solo texto)"),
]


def _predecir(classifier: ZeroShotSemanticClassifier, caso: CasoRelacion) -> dict:
    return classifier.classify(
        caso.diagnostico,
        caso.procedimiento,
        cups_facturado=caso.cups,
        cie10=caso.cie10,
    )


@pytest.fixture(scope="module")
def classifier_sin_modelo() -> ZeroShotSemanticClassifier:
    """Clasificador con ruta vacía: los tests no requieren pesos DL."""
    return ZeroShotSemanticClassifier(ruta_modelo="/ruta/inexistente")


def _metricas(classifier: ZeroShotSemanticClassifier) -> dict:
    casos = CASOS_RELACIONADOS + CASOS_NO_RELACIONADOS
    tp = fp = fn = tn = 0
    fallas: list[str] = []
    for caso in casos:
        clase = _predecir(classifier, caso)["clase"]
        alerto = clase == "DIAGNOSTICO_NO_RELACIONADO"
        if caso.relacionado and not alerto:
            tn += 1
        elif caso.relacionado and alerto:
            fp += 1
            fallas.append(f"FP: {caso.diagnostico} / {caso.procedimiento}")
        elif not caso.relacionado and alerto:
            tp += 1
        else:
            fn += 1
            fallas.append(f"FN: {caso.diagnostico} / {caso.procedimiento}")
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision,
            "recall": recall, "f1": f1, "fallas": fallas}


# ---------------------------------------------------------------------------
# Detección individual (cada caso curado debe clasificar bien)
# ---------------------------------------------------------------------------
def test_todos_los_no_relacionados_detectados(classifier_sin_modelo):
    for caso in CASOS_NO_RELACIONADOS:
        resultado = _predecir(classifier_sin_modelo, caso)
        assert resultado["clase"] == "DIAGNOSTICO_NO_RELACIONADO", (
            f"No se detectó: {caso.diagnostico} / {caso.procedimiento} "
            f"(cie10={caso.cie10}, cups={caso.cups}) → {resultado}"
        )
        assert resultado["semaforo"] == "ROJO"
        assert resultado["fuente"] in {"regla_cie10_cups", "regla_texto"}


def test_ningun_relacionado_genera_falsa_alerta(classifier_sin_modelo):
    for caso in CASOS_RELACIONADOS:
        resultado = _predecir(classifier_sin_modelo, caso)
        assert resultado["clase"] == "CONSISTENTE", (
            f"Falsa alerta: {caso.diagnostico} / {caso.procedimiento} "
            f"(cie10={caso.cie10}, cups={caso.cups}) → {resultado}"
        )
        assert resultado["semaforo"] == "VERDE"


# ---------------------------------------------------------------------------
# Métricas globales (contrato de calidad del detector)
# ---------------------------------------------------------------------------
def test_metricas_globales_superan_umbral(classifier_sin_modelo):
    m = _metricas(classifier_sin_modelo)
    assert m["precision"] >= 0.95, f"Precisión baja: {m}"
    assert m["recall"] >= 0.95, f"Recall bajo: {m}"
    assert m["f1"] >= 0.95, f"F1 bajo: {m}"
    assert m["fp"] == 0, f"Falsas alertas esperadas en 0: {m['fallas']}"
    assert m["fn"] == 0, f"No detecciones esperadas en 0: {m['fallas']}"


def test_metricas_validas_en_datos_con_solo_texto():
    """Sin códigos CIE-10/CUPS: el fallback textual debe mantener el nivel."""
    classifier = ZeroShotSemanticClassifier(ruta_modelo="/ruta/inexistente")
    tp = fp = fn = tn = 0
    for caso in CASOS_RELACIONADOS + CASOS_NO_RELACIONADOS:
        if caso.cie10 is not None or caso.cups is not None:
            continue
        clase = _predecir(classifier, caso)["clase"]
        alerto = clase == "DIAGNOSTICO_NO_RELACIONADO"
        if caso.relacionado and not alerto:
            tn += 1
        elif caso.relacionado and alerto:
            fp += 1
        elif not caso.relacionado and alerto:
            tp += 1
        else:
            fn += 1
    assert fp == 0 and fn == 0, f"solo-texto: tp={tp} fp={fp} fn={fn} tn={tn}"


# ---------------------------------------------------------------------------
# El modelo DL no decide: el detector funciona con pesos y sin ellos
# ---------------------------------------------------------------------------
def test_rendimiento_con_modelo_real_si_disponible():
    classifier = get_classifier()
    if not classifier.disponible:
        pytest.skip("Pesos RoBERTa clínico no descargados")
    m = _metricas(classifier)
    assert m["precision"] >= 0.95 and m["recall"] >= 0.95 and m["f1"] >= 0.95, m


@pytest.mark.slow
def test_coseno_no_invierte_decision_de_conocimiento():
    """Aunque el coseno RoBERTa puntúe alto, la clase la decide la capa de
    conocimiento (evita las falsas alertas masivas del enfoque anterior)."""
    classifier = get_classifier()
    if not classifier.disponible:
        pytest.skip("Pesos RoBERTa clínico no descargados")
    resultado = classifier.classify(
        diagnostico="Infarto agudo del miocardio",
        procedimiento="Angioplastia coronaria",
        cie10="I21",
        cups_facturado="391201",
    )
    assert resultado["clase"] == "CONSISTENTE"
    assert resultado["fuente"] == "regla_cie10_cups"


# ---------------------------------------------------------------------------
# Integridad de la base de conocimiento
# ---------------------------------------------------------------------------
def test_capitulos_cie10_validos():
    assert capitulo_cie10("I219") == "I"
    assert capitulo_cie10("H269") == "H"
    assert capitulo_cie10("") is None
    assert capitulo_cie10("no-es-codigo") is None


def test_grupo_cups_extraido_correctamente():
    assert grupo_cups("391201") == "39"
    assert grupo_cups("871111-M") == "87"
    assert grupo_cups("") is None
    assert grupo_cups("5") is None


def test_base_conocimiento_cubre_casos_curated():
    """Todo código CIE-10 y grupo CUPS de los casos curados está cubierto por
    la base de conocimiento (evita decisiones silenciosas SIN_EVIDENCIA)."""
    for caso in CASOS_RELACIONADOS + CASOS_NO_RELACIONADOS:
        if caso.cie10:
            assert capitulo_cie10(caso.cie10) is not None, caso.cie10
        if caso.cups:
            assert grupo_cups(caso.cups) is not None, caso.cups


def test_grupos_cups_definidos_tienen_capitulos():
    for grupo in CUPS_GRUPO_CAPITULOS:
        assert len(grupo) == 2 and grupo.isdigit()
        for cap in CUPS_GRUPO_CAPITULOS[grupo]:
            assert cap in CIE10_CAPITULOS, f"Capítulo CIE-10 desconocido: {cap}"


# ---------------------------------------------------------------------------
# Precedencias y contrato de salida
# ---------------------------------------------------------------------------
def test_regla_cups_es_prioritaria(classifier_sin_modelo):
    """Regla exacta CUPS (HC != facturado) precede a la capa de conocimiento."""
    resultado = classifier_sin_modelo.classify(
        diagnostico="Infarto agudo del miocardio",
        procedimiento="Angioplastia coronaria",
        cups_hc="391201",
        cups_facturado="881332",
        cie10="I21",
    )
    assert resultado["clase"] == "CODIGO_NO_COINCIDE"
    assert resultado["fuente"] == "regla_cups"


def test_contrato_salida_no_relacionado(classifier_sin_modelo):
    resultado = _predecir(classifier_sin_modelo, CASOS_NO_RELACIONADOS[0])
    assert set(resultado) >= {
        "clase",
        "confianza",
        "scores",
        "semaforo",
        "fuente",
        "modelo_usado",
    }
    assert 0.0 < resultado["confianza"] <= 1.0
    assert "diagnostico" in resultado["scores"]


def test_consulta_generica_nunca_alerta(classifier_sin_modelo):
    resultado = classifier_sin_modelo.classify(
        diagnostico="Hipertension esencial",
        procedimiento="Consulta de control por especialista",
        cups_facturado="890301",
        cie10="I10",
    )
    assert resultado["clase"] == "CONSISTENTE"
    assert resultado["fuente"] == "sin_evidencia"
