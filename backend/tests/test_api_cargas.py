"""Subida real por la API: archivos inválidos, cuatro archivos, CSV unificado y semilla."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import iniciar_sesion_prueba
from app.core.database import SesionLocal, inicializar_bd
from app.main import app
from app.models.carga import Carga
from app.models.validacion import Validacion

RAIZ = Path(__file__).resolve().parents[2]
ENTREGA = RAIZ / "others" / "data_entregada_IPS"
ARCHIVOS = {
    "pacientes": "01_pacientes",
    "atenciones": "02_atenciones",
    "historia_clinica": "03_historia_clinica_detalle",
    "prefactura": "04_prefactura",
}


def _limpiar() -> None:
    inicializar_bd()
    db = SesionLocal()
    db.query(Validacion).delete()
    db.query(Carga).delete()
    db.commit()
    db.close()


@pytest.fixture(scope="module")
def cliente():
    _limpiar()
    with TestClient(app) as c:  # arranca con la semilla
        iniciar_sesion_prueba(c)
        yield c
    _limpiar()


def _entrega(**cambios) -> dict:
    if not (ENTREGA / "04_prefactura.csv").exists():
        pytest.skip("Datos entregados por la IPS no disponibles")
    archivos = {
        campo: (f"{campo}.csv", (ENTREGA / f"{origen}.csv").read_bytes(), "text/csv")
        for campo, origen in ARCHIVOS.items()
    }
    archivos.update(cambios)
    return archivos


def _resumen(cliente, carga_id: str) -> dict:
    return cliente.get("/api/v1/validaciones/resumen", params={"carga_id": carga_id}).json()


def _terminada(cliente, respuesta) -> str:
    assert respuesta.status_code == 202, respuesta.text
    carga_id = respuesta.json()["carga_id"]
    carga = cliente.get(f"/api/v1/cargas/{carga_id}").json()
    assert carga["estado"] == "lista", carga
    assert carga["ia_estado"] in ("lista", "error"), carga
    return carga_id


def test_la_semilla_pasa_por_las_mismas_reglas(cliente):
    resumen = _resumen(cliente, "seed-inicial")
    assert resumen["total_registros"] > 3000
    assert resumen["por_estado"]["COINCIDE"] > 0
    # Lo no facturado vale algo y el total sin soporte coincide con su desglose.
    assert resumen["valor_no_facturado_estimado"] > 0
    assert sum(c["cobros"] for c in resumen["cobros_sin_soporte"]) == resumen["por_flag"]["SIN_SOPORTE_CLINICO"]


@pytest.mark.parametrize(("campo", "nombre", "contenido", "esperado"), [
    ("prefactura", "prefactura.xlsx", b"PK\x03\x04", "No se pudo leer"),
    ("prefactura", "prefactura.exe", b"MZ", "extensión"),
    ("prefactura", "prefactura.csv", b"", "vacío"),
    ("prefactura", "prefactura.csv", b"id_prefactura,id_atencion\nP1,A1\n", "Faltan columnas"),
    ("pacientes", "../pacientes.csv", b"a,b\n1,2\n", "ruta"),
    ("pacientes", "pacientes.csv", b"id_paciente\x00,sexo\n1,M\n", "texto"),
])
def test_rechaza_archivos_invalidos_sin_crear_la_carga(cliente, campo, nombre, contenido, esperado):
    antes = cliente.get("/api/v1/cargas").json()["total"]
    respuesta = cliente.post("/api/v1/cargas", files=_entrega(**{campo: (nombre, contenido, "text/csv")}))
    assert respuesta.status_code == 400, respuesta.text
    assert esperado in respuesta.json()["detail"]["mensaje"]
    assert cliente.get("/api/v1/cargas").json()["total"] == antes


def test_unificado_sin_columnas_se_rechaza(cliente):
    respuesta = cliente.post(
        "/api/v1/cargas/unificado", files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")}
    )
    assert respuesta.status_code == 400
    assert "Faltan columnas" in respuesta.json()["detail"]["mensaje"]


def test_cuatro_archivos_y_su_reimportacion_dan_las_mismas_cifras(cliente):
    carga = _terminada(cliente, cliente.post("/api/v1/cargas", files=_entrega()))
    original = _resumen(cliente, carga)
    assert original["total_registros"] < 3200  # antes: 3.405 por filas multiplicadas
    assert original["carga_activa"] == carga

    exportado = cliente.get("/api/v1/validaciones/export/completo", params={"carga_id": carga}).text
    filas = list(csv.DictReader(io.StringIO(exportado)))
    assert len(filas) == original["total_registros"]
    assert {"INCOMPATIBLE_SEXO", "valor_estimado", "advertencia_codigo"} <= set(filas[0])

    copia = _terminada(cliente, cliente.post(
        "/api/v1/cargas/unificado",
        files={"file": ("copia.csv", exportado.encode("utf-8"), "text/csv")},
    ))
    repetido = _resumen(cliente, copia)
    for clave in (
        "total_registros", "total_inconsistencias", "por_estado", "por_flag", "por_severidad",
        "valor_inconsistencias", "valor_no_facturado_estimado",
    ):
        assert repetido[clave] == original[clave], clave
