import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def cliente():
    """Cliente HTTP para pruebas de humo de la API."""
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def test_salud(cliente):
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json()["status"] == "ok"


def test_meta(cliente):
    respuesta = cliente.get("/api/v1/meta")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert "version" in datos
    assert datos["total_validaciones"] > 0


def test_lista_validaciones(cliente):
    respuesta = cliente.get("/api/v1/validaciones?page=1&page_size=10")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert len(datos["items"]) > 0
    assert datos["page"] == 1
    assert "id_atencion" in datos["items"][0]
    assert "CANTIDAD_DISCORDANTE" in datos["items"][0]


def test_resumen_validaciones(cliente):
    respuesta = cliente.get("/api/v1/validaciones/resumen")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["total_registros"] > 3000
    assert "total_atenciones" in datos


def test_estado_inferencia(cliente):
    respuesta = cliente.get("/api/v1/inferencia/status")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["ml"]["disponible"] is True
    assert datos["dl"]["disponible"] is True


def test_lista_modelos(cliente):
    respuesta = cliente.get("/api/v1/modelos")
    assert respuesta.status_code == 200
    assert len(respuesta.json()["modelos"]) == 2


def test_esquema_validaciones(cliente):
    respuesta = cliente.get("/api/v1/validaciones/schema")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["total_campos"] > 30


def test_exportar_csv(cliente):
    respuesta = cliente.get("/api/v1/validaciones/export?format=csv")
    assert respuesta.status_code == 200
    assert "text/csv" in respuesta.headers["content-type"]
    assert "id_atencion" in respuesta.text


def test_inferencia_ml(cliente):
    respuesta = cliente.post(
        "/api/v1/inferencia/ml",
        json={"id_atencion": "ATN-000005"},
    )
    assert respuesta.status_code == 200
    assert "alertas" in respuesta.json()
