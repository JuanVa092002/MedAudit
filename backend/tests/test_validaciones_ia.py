"""Pruebas del enriquecimiento IA y de la sintesis de alertas/severidad."""

import pytest

from app.api.v1.validaciones import _sintetizar_alertas_y_severidad
from app.ml.service import servicio_modelos

COLUMNAS_IA = [
    "DIAGNOSTICO_NO_RELACIONADO",
    "CODIGO_NO_COINCIDE",
    "justificacion",
    "accion_recomendada",
]


@pytest.fixture(autouse=True)
def _decidir_match_por_defecto(monkeypatch):
    """Por defecto, el cross-encoder pairwise responde "coincide" (0) sin cargar
    el modelo real de 485 MB. Los tests que validan la rama de mismatch la
    sobreescriben con su propio ``monkeypatch.setattr``.
    """
    from app.ml.retrieval_cups.compositor import Decision

    def _decidir(texto, cups_fact, catalogo, modelo, tokenizer, **kw):
        return Decision(
            codigo_no_coincide=0,
            justificacion=(
                "El texto clinico describe el mismo procedimiento que la "
                "descripcion CUPS facturada (sin contradiccion de atributos)."
            ),
            accion_recomendada="aceptar",
        )

    monkeypatch.setattr("app.ml.service.decidir", _decidir)


def _registro(**overrides) -> dict:
    base = {
        "id_detalle": "DET-1",
        "id_atencion": "ATN-1",
        "codigo_cups": "391201",
        "codigo_cups_facturado": "391201",
        "diagnostico_principal_cie10_atencion": "I21",
        "descripcion_diagnostico_atencion": "Infarto agudo del miocardio",
        "descripcion": "Angioplastia coronaria",
        "descripcion_servicio_facturado": "Angioplastia coronaria",
        "CANTIDAD_DISCORDANTE": 0,
        "NO_FACTURADO": 0,
        "SIN_SOPORTE_CLINICO": 0,
        "VALIDADO": 0,
        "cantidad_realizada": 1,
        "cantidad_facturada": 1,
        "inconsistencia": "NO",
        "descripcion_inconsistencia": "",
        "alerta_principal": "CONSISTENTE",
        "severidad": "NINGUNA",
    }
    base.update(overrides)
    return base


# --- Enrichment: 4 columnas IA + VALIDADO ---


def test_enriquecer_consistente_multi_label():
    fila = servicio_modelos.enriquecer_registros_con_ia([_registro(VALIDADO=1)])[0]
    assert fila["DIAGNOSTICO_NO_RELACIONADO"] == 0
    assert fila["CODIGO_NO_COINCIDE"] == 0
    assert "VALIDACION:" in fila["justificacion"]
    assert "AUTOMATICA" not in fila["justificacion"]
    assert "ACCION" not in fila["justificacion"]
    assert "sin observaciones" not in fila["justificacion"]
    assert "sin observaciones" in fila["accion_recomendada"]
    assert fila["VALIDADO"] == 1
    for col in COLUMNAS_IA:
        assert col in fila


def test_enriquecer_diagnostico_no_relacionado_justificacion_acortada():
    fila = servicio_modelos.enriquecer_registros_con_ia(
        [
            _registro(
                VALIDADO=1,
                diagnostico_principal_cie10_atencion="M54",
                descripcion_diagnostico_atencion="Lumbago no especificado",
                codigo_cups="881332",
                codigo_cups_facturado="881332",
                descripcion="Ecografia obstetrica",
                descripcion_servicio_facturado="Ecografia obstetrica",
            )
        ]
    )[0]
    assert fila["DIAGNOSTICO_NO_RELACIONADO"] == 1
    assert fila["VALIDADO"] == 0
    just = fila["justificacion"]
    assert "No existe relacion clinica esperada" in just
    assert "CUPS ('881332')" in just
    assert "CIE-10 M54" in just
    assert "ACCION" not in just
    assert "sin observaciones" not in just
    acc = fila["accion_recomendada"]
    assert "revisar manualmente" in acc
    assert "sin observaciones" not in acc


def test_enriquecer_codigo_no_coincide_binario():
    fila = servicio_modelos.enriquecer_registros_con_ia(
        [_registro(VALIDADO=1, codigo_cups="391201", codigo_cups_facturado="881332")]
    )[0]
    assert fila["CODIGO_NO_COINCIDE"] == 1
    assert fila["DIAGNOSTICO_NO_RELACIONADO"] == 0
    assert fila["VALIDADO"] == 0
    assert "no coincide" in fila["justificacion"]
    assert "ACCION" not in fila["justificacion"]


def test_enriquecer_codigo_no_coincide_por_pairwise(monkeypatch):
    """HC y prefactura traen el mismo codigo, pero no corresponde al texto clinico.

    La regla exacta no dispara (codigos iguales); el cross-encoder pairwise detecta
    que el codigo facturado es inconsistente con la descripcion clinica.
    """
    from app.ml.retrieval_cups.compositor import Decision

    def _decidir(texto, cups_fact, catalogo, modelo, tokenizer, **kw):
        return Decision(
            codigo_no_coincide=1,
            justificacion=(
                f"El modelo semantico indica que el texto clinico '{texto}' no "
                f"describe el mismo procedimiento que el CUPS facturado "
                f"'{cups_fact}' ('ECOGRAFIA OBSTETRICA')."
            ),
            accion_recomendada="revisar",
        )

    monkeypatch.setattr("app.ml.service.decidir", _decidir)
    fila = servicio_modelos.enriquecer_registros_con_ia(
        [
            _registro(
                VALIDADO=1,
                codigo_cups="881332",
                codigo_cups_facturado="881332",
                descripcion="Angioplastia coronaria",
                descripcion_servicio_facturado="Angioplastia coronaria",
            )
        ]
    )[0]
    assert fila["CODIGO_NO_COINCIDE"] == 1
    assert fila["VALIDADO"] == 0
    just = fila["justificacion"]
    assert "Angioplastia coronaria" in just
    assert "881332" in just
    assert "TextCNN" not in just


def test_orden_justificacion_alineado_con_alertas():
    """alertas[i] debe corresponder a justificacion[i] y accion[i]."""
    from app.api.v1.validaciones import _ALERTAS_SEVERIDAD, _sintetizar_alertas_y_severidad

    recs = [
        _registro(
            VALIDADO=0,
            NO_FACTURADO=1,
            CANTIDAD_DISCORDANTE=1,
            cantidad_realizada=1,
            cantidad_facturada=0,
            codigo_cups="890201",
            codigo_cups_facturado="",
            descripcion="Consulta medicina general",
            descripcion_servicio_facturado="",
            diagnostico_principal_cie10_atencion="K358",
            descripcion_diagnostico_atencion="Apendicitis aguda, otra y no especificada",
        )
    ]
    # Forzar DIAG via knowledge: usar un caso que dispare NO_RELACIONADO si aplica;
    # si no, setear el flag tras enriquecer no ayuda — enriquecer recalcula.
    # Enriquecer con CUPS facturado vacío + procedimiento vacío no dispara DIAG.
    # Usamos procedimiento distinto al diagnóstico.
    recs[0]["descripcion_servicio_facturado"] = "Artroscopia de rodilla"
    recs[0]["codigo_cups_facturado"] = "812200"
    # NO_FACTURADO con cups facturado set contradicts SOLO_HC semantics but flags are explicit.
    servicio_modelos.enriquecer_registros_con_ia(recs)
    # Asegurar flags del escenario del usuario (forzar bins estructurales).
    recs[0]["NO_FACTURADO"] = 1
    recs[0]["CANTIDAD_DISCORDANTE"] = 1
    # Re-componer con flags forzados sobre el estado materializado:
    from app.ml.service import _componer_auditoria_multilabel

    just, acc = _componer_auditoria_multilabel(
        cantidad_discordante=True,
        no_facturado=True,
        sin_soporte_clinico=False,
        diagnostico_no_relacionado=True,
        codigo_no_coincide=False,
        cantidad_realizada=1,
        cantidad_facturada=0,
        cups_hc="890201",
        cups_facturado="812200",
        diagnostico="Apendicitis aguda, otra y no especificada",
        cie10="K358",
        texto_clinico="Consulta medicina general",
    )
    recs[0]["justificacion"] = just
    recs[0]["accion_recomendada"] = acc
    recs[0]["DIAGNOSTICO_NO_RELACIONADO"] = 1
    recs[0]["CODIGO_NO_COINCIDE"] = 0
    recs[0]["NO_FACTURADO"] = 1
    recs[0]["CANTIDAD_DISCORDANTE"] = 1
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    alertas = [a.strip() for a in f["alertas"].split("|")]
    justs = [j.strip() for j in f["justificacion"].split("|")]
    accs = [a.strip() for a in f["accion_recomendada"].split("|")]
    assert len(alertas) == len(justs) == len(accs)
    # Orden canónico de _ALERTAS_SEVERIDAD
    esperadas = [n for n, _ in _ALERTAS_SEVERIDAD if f.get(n)]
    assert alertas == esperadas
    assert "no aparece en la prefactura" in justs[alertas.index("NO_FACTURADO")]
    assert "Cantidad realizada" in justs[alertas.index("CANTIDAD_DISCORDANTE")]
    assert "relacion clinica" in justs[alertas.index("DIAGNOSTICO_NO_RELACIONADO")]
    assert "812200" in justs[alertas.index("DIAGNOSTICO_NO_RELACIONADO")]


def test_enriquecer_degrada_sin_modelo_pairwise(monkeypatch):
    """Si el modelo pairwise no esta descargado, queda solo la regla exacta."""
    from transformers import AutoModelForSequenceClassification

    def _fail(*a, **kw):
        raise FileNotFoundError("Modelo pairwise no descargado")

    monkeypatch.setattr(
        AutoModelForSequenceClassification, "from_pretrained", _fail
    )
    servicio_modelos._pairwise_model = None
    servicio_modelos._pairwise_tokenizer = None
    fila = servicio_modelos.enriquecer_registros_con_ia([_registro(VALIDADO=1)])[0]
    assert fila["CODIGO_NO_COINCIDE"] == 0
    assert fila["VALIDADO"] == 1
    assert "VALIDACION:" in fila["justificacion"]


# --- Sintesis: alertas + severidad (export) ---


def test_sintetizar_alertas_consistente():
    recs = [_registro(VALIDADO=1)]
    servicio_modelos.enriquecer_registros_con_ia(recs)
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    assert f["alertas"] == "CONSISTENTE"
    assert f["severidad"] == ""
    assert "inconsistencia" not in f
    assert "descripcion_inconsistencia" not in f
    assert "alerta_principal" not in f


def test_sintetizar_alertas_diagnostico_no_relacionado():
    recs = [
        _registro(
            VALIDADO=1,
            diagnostico_principal_cie10_atencion="M54",
            descripcion_diagnostico_atencion="Lumbago no especificado",
            codigo_cups="881332",
            codigo_cups_facturado="881332",
            descripcion="Ecografia obstetrica",
            descripcion_servicio_facturado="Ecografia obstetrica",
        )
    ]
    servicio_modelos.enriquecer_registros_con_ia(recs)
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    assert f["alertas"] == "DIAGNOSTICO_NO_RELACIONADO"
    assert f["severidad"] == "MEDIA"


def test_sintetizar_alertas_codigo_no_coincide():
    recs = [_registro(VALIDADO=1, codigo_cups="391201", codigo_cups_facturado="881332")]
    servicio_modelos.enriquecer_registros_con_ia(recs)
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    assert f["alertas"] == "CODIGO_NO_COINCIDE"
    assert f["severidad"] == "MEDIA"


def test_sintetizar_alertas_cantidad_discordante():
    recs = [_registro(VALIDADO=1, CANTIDAD_DISCORDANTE=1, cantidad_realizada=2, cantidad_facturada=1)]
    servicio_modelos.enriquecer_registros_con_ia(recs)
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    assert f["alertas"] == "CANTIDAD_DISCORDANTE"
    assert f["severidad"] == "MEDIA"


def test_sintetizar_alertas_multiples_y_severidad_alta_prioritaria():
    recs = [
        _registro(
            VALIDADO=1,
            codigo_cups="391201",
            codigo_cups_facturado="881332",
            diagnostico_principal_cie10_atencion="M54",
            descripcion_diagnostico_atencion="Lumbago no especificado",
            descripcion="Ecografia obstetrica",
            descripcion_servicio_facturado="Ecografia obstetrica",
            CANTIDAD_DISCORDANTE=1,
            cantidad_realizada=3,
            cantidad_facturada=1,
        )
    ]
    servicio_modelos.enriquecer_registros_con_ia(recs)
    _sintetizar_alertas_y_severidad(recs)
    f = recs[0]
    assert "CODIGO_NO_COINCIDE" in f["alertas"]
    assert "CANTIDAD_DISCORDANTE" in f["alertas"]
    assert "DIAGNOSTICO_NO_RELACIONADO" in f["alertas"]
    assert f["severidad"] == "MEDIA"
