"""Cruce historia ↔ prefactura: emparejamiento, dinero y medición contra el cruce oficial."""

from __future__ import annotations

import shutil
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from app.services.conciliacion import (
    codigo_seguro,
    conciliar_lineas,
    construir_registros,
    lineas_desde_unificado,
)
from app.services.etl import ejecutar_etl

RAIZ = Path(__file__).resolve().parents[2]
ENTREGA = RAIZ / "others" / "data_entregada_IPS"
DEMO = RAIZ / "others" / "data" / "datos_unificados_validaciones.csv"


def _hc(det, codigo, cantidad=1, atn="ATN-1", soporte="SI", desc=None):
    return {
        "id_detalle": det, "id_atencion": atn, "codigo_cups": codigo,
        "descripcion": desc or f"proc {codigo}", "cantidad_realizada": cantidad,
        "soporte_clinico": soporte,
    }


def _pf(pid, codigo, cantidad=1, atn="ATN-1", unitario=1000):
    return {
        "id_prefactura": pid, "id_atencion": atn, "codigo_cups_facturado": codigo,
        "descripcion_servicio_facturado": f"proc {codigo}", "cantidad_facturada": cantidad,
        "valor_unitario": unitario, "valor_total": unitario * cantidad,
    }


def _registros(hc, pf):
    return construir_registros(hc, pf, {}, {})


# --- Emparejamiento -----------------------------------------------------------
def test_lineas_repetidas_no_se_multiplican():
    """Dos cobros del mismo código contra dos realizaciones son 2 filas, no 4."""
    filas = _registros(
        [_hc("D1", "890201"), _hc("D2", "890201")],
        [_pf("P1", "890201"), _pf("P2", "890201")],
    )
    assert len(filas) == 2
    assert {f["id_detalle"] for f in filas} == {"D1", "D2"}
    assert {f["id_prefactura"] for f in filas} == {"P1", "P2"}
    assert sum(f["valor_total"] for f in filas) == 2000


def test_cobro_de_mas_queda_sin_soporte():
    filas = _registros([_hc("D1", "890201")], [_pf("P1", "890201"), _pf("P2", "890201")])
    estados = Counter(f["estado_conciliacion"] for f in filas)
    assert estados == {"COINCIDE": 1, "SOLO_PREFACTURA": 1}


def test_entre_varias_del_mismo_codigo_prefiere_la_misma_cantidad():
    filas = _registros([_hc("D1", "902210", 3)], [_pf("P1", "902210", 1), _pf("P2", "902210", 3)])
    pareada = next(f for f in filas if f["estado_conciliacion"] == "COINCIDE")
    assert pareada["id_prefactura"] == "P2"
    assert not pareada["cantidad_discordante"]


def test_codigo_distinto_en_la_misma_atencion_es_un_solo_registro():
    filas = _registros([_hc("D1", "881201")], [_pf("P1", "881332")])
    assert len(filas) == 1
    assert filas[0]["estado_conciliacion"] == "COINCIDE"
    assert (filas[0]["codigo_cups"], filas[0]["codigo_cups_facturado"]) == ("881201", "881332")


def test_no_se_empareja_entre_atenciones():
    filas = _registros([_hc("D1", "890201", atn="A")], [_pf("P1", "890201", atn="B")])
    assert sorted(f["estado_conciliacion"] for f in filas) == [
        "SOLO_HISTORIA_CLINICA", "SOLO_PREFACTURA",
    ]


@pytest.mark.parametrize(("entrada", "salida"), [
    ("890201", "890201"), (890201.0, "890201"), ("890201-m", "890201-M"), (" ", None), (None, None),
])
def test_codigo_se_lee_como_texto(entrada, salida):
    assert codigo_seguro(entrada) == salida


def test_no_facturado_estima_valor_con_la_tarifa_de_la_prefactura():
    hc = [_hc("D1", "871111", 2, atn="A"), _hc("D2", "999999", atn="B")]
    pf = [_pf("P1", "871111", atn="C", unitario=40000), _pf("P2", "871111", atn="D", unitario=60000)]
    por_detalle = {f["id_detalle"]: f for f in _registros(hc, pf) if f["id_detalle"]}
    assert por_detalle["D1"]["valor_estimado"] == 100000  # mediana 50.000 × 2
    assert por_detalle["D2"]["valor_estimado"] == 0  # sin tarifa no se inventa


def test_unificado_descarta_filas_duplicadas_y_banderas_ajenas():
    fila = {
        "id_atencion": "A", "id_detalle": "D1", "id_prefactura": "P1", "codigo_cups": "890201",
        "codigo_cups_facturado": "890201", "cantidad_realizada": 1, "cantidad_facturada": 1,
        "soporte_clinico": "SI", "NO_FACTURADO": 1, "sexo_paciente": "F",
        "id_paciente_unificado": "PAC-1",
    }
    historia, prefactura, atenciones, pacientes = lineas_desde_unificado(pd.DataFrame([fila, fila]))
    filas = construir_registros(historia, prefactura, atenciones, pacientes)
    assert len(filas) == 1
    assert not filas[0]["no_facturado"]
    assert filas[0]["sexo_paciente"] == "F"


def test_demo_unificada_no_duplica_lineas():
    df = pd.read_csv(DEMO, encoding="utf-8-sig", dtype={"codigo_cups": str, "codigo_cups_facturado": str})
    filas = construir_registros(*lineas_desde_unificado(df))
    for columna in ("id_detalle", "id_prefactura"):
        ids = [f[columna] for f in filas if f[columna]]
        assert len(ids) == len(set(ids)) == df[columna].dropna().nunique()


# --- Contra el cruce oficial de la IPS ---------------------------------------
@pytest.fixture(scope="module")
def entrega(tmp_path_factory) -> Path:
    if not (ENTREGA / "05_cruce_validacion.csv").exists():
        pytest.skip("Datos entregados por la IPS no disponibles")
    carpeta = tmp_path_factory.mktemp("entrega")
    for origen, destino in (
        ("01_pacientes", "pacientes"), ("02_atenciones", "atenciones"),
        ("03_historia_clinica_detalle", "historia_clinica"), ("04_prefactura", "prefactura"),
    ):
        shutil.copy(ENTREGA / f"{origen}.csv", carpeta / f"{destino}.csv")
    return carpeta


def test_cada_linea_entregada_aparece_una_sola_vez(entrega):
    filas = ejecutar_etl(entrega)
    hc = pd.read_csv(entrega / "historia_clinica.csv")
    pf = pd.read_csv(entrega / "prefactura.csv")
    assert sorted(f["id_detalle"] for f in filas if f["id_detalle"]) == sorted(hc.id_detalle)
    assert sorted(f["id_prefactura"] for f in filas if f["id_prefactura"]) == sorted(pf.id_prefactura)
    assert sum(f["valor_total"] for f in filas) == pf.valor_total.sum()


# Cada hallazgo se identifica por la línea que se audita: lo cobrado para código
# y cantidad, lo realizado para lo que no se facturó.
@pytest.mark.parametrize(("alerta", "clave", "min_aciertos", "max_falsos"), [
    ("NO_FACTURADO", "id_detalle", 139, 3),
    ("CANTIDAD_DISCORDANTE", "id_prefactura", 68, 2),
    ("CODIGO_NO_COINCIDE", "id_prefactura", 113, 11),
])
def test_coincide_con_el_cruce_oficial(entrega, alerta, clave, min_aciertos, max_falsos):
    filas = ejecutar_etl(entrega)
    if alerta == "CODIGO_NO_COINCIDE":
        marcadas = [
            f for f in filas
            if f["codigo_cups"] and f["codigo_cups_facturado"]
            and f["codigo_cups"] != f["codigo_cups_facturado"]
        ]
    else:
        marcadas = [f for f in filas if f[alerta.lower()]]
    sistema = {f[clave] for f in marcadas}
    cruce = pd.read_csv(ENTREGA / "05_cruce_validacion.csv")
    columna = "id_detalle_hc" if clave == "id_detalle" else clave
    oficial = set(cruce[cruce.tipo_alerta == alerta][columna].dropna())
    assert len(sistema & oficial) >= min_aciertos, (len(sistema & oficial), len(oficial))
    assert len(sistema - oficial) <= max_falsos, len(sistema - oficial)


def test_pares_coinciden_con_los_conteos_del_emparejamiento():
    """``conciliar_lineas`` nunca produce más filas que líneas de entrada."""
    hc = [_hc(f"D{i}", str(100 + i % 3)) for i in range(9)]
    pf = [_pf(f"P{i}", str(100 + i % 4)) for i in range(7)]
    pares = conciliar_lineas(hc, pf)
    assert len(pares) == 9
    assert sum(1 for a, _ in pares if a) == 9
    assert sum(1 for _, b in pares if b) == 7
