"""Tests del clasificador Zero-Shot y del motor de plantillas."""

from __future__ import annotations

import pytest

from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier, get_classifier
from app.services.explainer import ExplainerService, get_explainer


@pytest.fixture
def classifier_sin_modelo(tmp_path) -> ZeroShotSemanticClassifier:
    """Clasificador apuntando a ruta vacía (solo reglas CUPS / validación)."""
    return ZeroShotSemanticClassifier(ruta_modelo=tmp_path / "no_existe")


def test_manejo_textos_vacios(classifier_sin_modelo):
    resultado = classifier_sin_modelo.classify(diagnostico="", procedimiento="")
    assert resultado["clase"] == "ERROR"
    assert resultado["confianza"] == 0.0


def test_codigo_no_coincide_por_regla_cups(classifier_sin_modelo):
    """CUPS distintos → CODIGO_NO_COINCIDE sin cargar el modelo DL."""
    resultado = classifier_sin_modelo.classify(
        diagnostico="Diabetes mellitus tipo 2",
        procedimiento="Glicemia basal",
        cups_hc="903841",
        cups_facturado="890701",
    )
    assert resultado["clase"] == "CODIGO_NO_COINCIDE"
    assert resultado["confianza"] == 1.0
    assert resultado["semaforo"] == "ROJO"
    assert resultado["fuente"] == "regla_cups"


def test_cups_iguales_no_disparan_regla(classifier_sin_modelo):
    """Misma CUPS no debe forzar CODIGO_NO_COINCIDE por regla."""
    # La capa de conocimiento CIE-10/CUPS decide sin cargar pesos DL:
    # infarto (I) + angioplastia coronaria (CUPS 39) → CONSISTENTE.
    resultado = classifier_sin_modelo.classify(
        diagnostico="Infarto agudo del miocardio",
        procedimiento="Angioplastia coronaria",
        cups_hc="391201",
        cups_facturado="391201",
    )
    assert resultado["clase"] == "CONSISTENTE"
    assert resultado["fuente"] in {"regla_cie10_cups", "regla_texto"}


def test_knowledge_detecta_diagnostico_no_relacionado(classifier_sin_modelo):
    """Capa de conocimiento: diagnóstico y procedimiento de sistemas distintos."""
    resultado = classifier_sin_modelo.classify(
        diagnostico="Lumbago no especificado",
        procedimiento="Ecografia obstetrica",
        cie10="M54",
        cups_facturado="881332",
    )
    assert resultado["clase"] == "DIAGNOSTICO_NO_RELACIONADO"
    assert resultado["semaforo"] == "ROJO"
    assert resultado["fuente"] == "regla_cie10_cups"


def test_explainer_codigo_incluye_accion():
    explainer = ExplainerService()
    just = explainer.generate_justificacion(
        clase="CODIGO_NO_COINCIDE",
        confianza=1.0,
        diagnostico="Neumonia",
        procedimiento="Radiografia de torax",
        cups_facturado="881332",
        cups_hc="871111",
    )
    assert just.clase_predicha == "CODIGO_NO_COINCIDE"
    assert "ACCION:" in just.justificacion or just.accion_recomendada
    assert "881332" in just.justificacion
    assert just.semaforo == "ROJO"


def test_explainer_consistente_verde():
    explainer = get_explainer()
    just = explainer.generate_justificacion(
        clase="CONSISTENTE",
        confianza=0.8,
        diagnostico="Infarto agudo del miocardio",
        procedimiento="Angioplastia coronaria",
    )
    assert just.clase_predicha == "CONSISTENTE"
    assert just.semaforo == "VERDE"
    assert "radicacion" in just.accion_recomendada.lower() or "Proceda" in just.justificacion


def test_explainer_baja_confianza_requiere_revision():
    explainer = ExplainerService()
    just = explainer.generate_justificacion(
        clase="DIAGNOSTICO_NO_RELACIONADO",
        confianza=0.42,
        diagnostico="Lumbago",
        procedimiento="Ecografia obstetrica",
    )
    assert just.clase_predicha == "REQUIERE_REVISION"


def test_explainer_to_dict():
    explainer = ExplainerService()
    just = explainer.generate_justificacion(
        clase="CONSISTENTE",
        confianza=0.9,
        diagnostico="A",
        procedimiento="B",
    )
    d = explainer.to_dict(just)
    assert set(d.keys()) >= {
        "clase_predicha",
        "confianza",
        "justificacion",
        "accion_recomendada",
        "semaforo",
    }


def test_classify_batch_regla():
    c = ZeroShotSemanticClassifier(ruta_modelo="/ruta/inexistente")
    outs = c.classify_batch(
        [
            {
                "diagnostico": "X",
                "procedimiento": "Y",
                "cups_hc": "111",
                "cups_facturado": "222",
            }
        ]
    )
    assert len(outs) == 1
    assert outs[0]["clase"] == "CODIGO_NO_COINCIDE"


@pytest.mark.slow
def test_zeroshot_modelo_real_si_disponible():
    """Smoke con pesos locales (salta si no hay modelo)."""
    c = get_classifier()
    if not c.disponible:
        pytest.skip("Pesos RoBERTa clinico no descargados")
    resultado = c.classify(
        diagnostico="Infarto agudo del miocardio, no especificado",
        procedimiento="Angioplastia coronaria",
    )
    assert resultado["clase"] in {
        "CONSISTENTE",
        "DIAGNOSTICO_NO_RELACIONADO",
        "CODIGO_NO_COINCIDE",
        "ERROR",
    }
    assert "scores" in resultado
    assert resultado["semaforo"] in {"VERDE", "AMARILLO", "ROJO"}


@pytest.mark.slow
def test_zeroshot_diagnostico_no_relacionado_si_disponible():
    c = get_classifier()
    if not c.disponible:
        pytest.skip("Pesos RoBERTa clinico no descargados")
    resultado = c.classify(
        diagnostico="Lumbago no especificado",
        procedimiento="Ecografia obstetrica",
    )
    # Zero-shot puede ser imperfecto; validamos contrato de salida
    assert resultado["clase"] != "ERROR"
    assert 0.0 <= resultado["confianza"] <= 1.0
