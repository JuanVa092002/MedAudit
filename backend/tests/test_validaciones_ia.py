"""Pruebas del enriquecimiento IA y de la sintesis de alertas/severidad."""

import pytest

from app.api.v1.validaciones import _sintetizar_alertas_y_severidad
from app.ml.codificacion.servicio import ServicioCodificacion
from app.ml.service import servicio_modelos

COLUMNAS_IA = [
    "DIAGNOSTICO_NO_RELACIONADO",
    "CODIGO_NO_COINCIDE",
    "justificacion",
    "accion_recomendada",
]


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
    assert "CUPS (881332)" in just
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


def test_enriquecer_codigo_no_coincide_por_textcnn():
    """HC y prefactura traen el mismo codigo, pero no corresponde al texto clinico.

    La regla exacta no dispara (codigos iguales); la verificacion DL
    predict-and-compare detecta que el codigo facturado es inconsistente con la
    descripcion clinica.
    """
    servicio = ServicioCodificacion(tarea="codigo_cups")
    if not (servicio.directorio / "textcnn" / "textcnn.pt").exists():
        pytest.skip("Artefacto TextCNN de codigo_cups no entrenado")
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
    assert "no coincide" in just
    assert "391201" in just
    assert "TextCNN" in just


def test_enriquecer_degrada_sin_artefactos_dl(monkeypatch):
    """Si los artefactos TextCNN no estan entrenados, queda solo la regla exacta."""
    intentos = []

    def _sin_artefactos(self, pares, *, modelo="textcnn"):
        intentos.append(len(pares))
        raise FileNotFoundError("Artefactos no entrenados")

    monkeypatch.setattr(ServicioCodificacion, "verificar_codigos", _sin_artefactos)
    fila = servicio_modelos.enriquecer_registros_con_ia([_registro(VALIDADO=1)])[0]
    assert intentos == [1], "la verificacion DL debe intentarse sobre el registro"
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
    assert f["severidad"] == "ALTA"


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
    assert f["severidad"] == "ALTA"
