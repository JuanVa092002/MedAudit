"""Archivos como los entrega cada clínica: separadores, Excel, números y convenciones."""

from __future__ import annotations

import io

import pandas as pd
import pytest

from app.services.lectura import leer_tabla, preparar_archivo, verificar_cruce

PREFACTURA = (
    "Número Atención;Código CUPS Facturado;Descripción Servicio Facturado;"
    "Cantidad Facturada;Valor Unitario\n"
    "00123;890201;Consulta de urgencias;1;$ 1.234.567,50\n"
)


def _leer(contenido: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(contenido), dtype=str, keep_default_na=False)


def _prefactura(texto: str = PREFACTURA, *, codificacion="cp1252", **ajustes) -> pd.DataFrame:
    ajustes.setdefault("columnas", {"prefactura": {"id_atencion": "Número Atención"}})
    return _leer(preparar_archivo(
        "prefactura.csv", texto.encode(codificacion), "prefactura",
        columnas=["id_prefactura", "valor_total", "eps"], ajustes=ajustes,
    ))


def test_csv_de_excel_en_espanol_con_columnas_propias():
    fila = _prefactura().iloc[0]
    assert fila["id_atencion"] == "00123"  # no pierde los ceros
    assert fila["valor_unitario"] == "1234567.5"
    assert fila["valor_total"] == "1234567.5"  # se calcula si no viene
    assert fila["id_prefactura"] == "F0000001"
    assert fila["eps"] == ""


@pytest.mark.parametrize(("texto", "esperado"), [
    ("45000", "45000"), ("45000.0", "45000"), ("12.500", "12500"), ("12,500", "12500"),
    ("1,234,567.50", "1234567.5"), ("1.234.567", "1234567"), ("COP 8 500", "8500"), ("0.5", "0.5"),
])
def test_formatos_de_dinero(texto, esperado):
    tabla = f'id_atencion|codigo_cups_facturado|descripcion_servicio_facturado|cantidad_facturada|valor_unitario\nA|890201|x|1|{texto}\n'
    assert _prefactura(tabla).iloc[0]["valor_unitario"] == esperado


def test_un_valor_que_no_se_entiende_rechaza_el_archivo():
    malo = PREFACTURA.replace("$ 1.234.567,50", "por definir")
    with pytest.raises(ValueError, match="valor_unitario.*fila 2: «por definir»"):
        _prefactura(malo)


def test_faltan_columnas_dice_cuales_trae():
    with pytest.raises(ValueError, match="Faltan columnas obligatorias: id_atencion.*Número Atención"):
        _prefactura(columnas={})


def test_excel_y_codigos_sin_cero_inicial():
    tabla = pd.DataFrame({
        "ID Atencion": ["A1"], "Codigo CUPS": ["10101"], "Descripcion": ["x"],
        "Cantidad Realizada": [2], "Soporte Clinico": ["Sí"],
    })
    buffer = io.BytesIO()
    tabla.to_excel(buffer, index=False)
    fila = _leer(preparar_archivo("hc.xlsx", buffer.getvalue(), "historia_clinica")).iloc[0]
    assert fila["soporte_clinico"] == "SI"
    assert fila["cantidad_realizada"] == "2"
    from app.ml.retrieval_cups.catalogo import cargar_catalogo
    esperado = "010101" if cargar_catalogo().obtener("010101") else "10101"
    assert fila["codigo_cups"] == esperado


@pytest.mark.parametrize(("valores", "esperado"), [
    (["M", "F"], ["M", "F"]),
    (["Masculino", "FEMENINO"], ["M", "F"]),
    (["H", "M"], ["M", "F"]),  # Hombre / Mujer: aquí «M» es mujer
    (["M", "I"], ["M", ""]),
])
def test_convenciones_de_sexo(valores, esperado):
    csv = "id_paciente,sexo\n" + "".join(f"P{i},{v}\n" for i, v in enumerate(valores))
    tabla = _leer(preparar_archivo("p.csv", csv.encode(), "pacientes"))
    assert list(tabla["sexo"]) == esperado


def test_la_clinica_puede_traducir_sus_codigos_de_sexo():
    csv = b"id_paciente,sexo\nP1,1\nP2,2\n"
    tabla = _leer(preparar_archivo(
        "p.csv", csv, "pacientes", ajustes={"valores": {"sexo": {"1": "M", "2": "F"}}}
    ))
    assert list(tabla["sexo"]) == ["M", "F"]


def test_filas_vacias_de_excel_no_cuentan():
    assert len(leer_tabla("a.csv", b"a,b\n1,2\n,\n,\n")) == 1


def test_archivos_de_periodos_distintos_se_rechazan():
    with pytest.raises(ValueError, match="mismo periodo"):
        verificar_cruce(b"id_atencion\nA1\n", b"id_atencion\nZ9\n")


def test_miles_de_codigos_sin_cero_no_releen_el_catalogo():
    import time

    filas = "".join("A;10101;x;1;100\n" for _ in range(20_000))
    cabecera = (
        "id_atencion;codigo_cups_facturado;descripcion_servicio_facturado;"
        "cantidad_facturada;valor_unitario\n"
    )
    inicio = time.perf_counter()
    preparar_archivo("p.csv", (cabecera + filas).encode(), "prefactura")
    assert time.perf_counter() - inicio < 10
