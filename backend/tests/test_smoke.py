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
    assert "valor_inconsistencias" in datos


def test_carga_unificada(cliente):
    from app.config import CSV_UNIFICADO_OFICIAL

    with CSV_UNIFICADO_OFICIAL.open("rb") as archivo:
        respuesta = cliente.post(
            "/api/v1/cargas/unificado",
            files={"file": ("datos_unificados_validaciones.csv", archivo, "text/csv")},
        )
    assert respuesta.status_code == 202
    carga_id = respuesta.json()["carga_id"]

    import time

    for _ in range(30):
        estado = cliente.get(f"/api/v1/cargas/{carga_id}").json()
        if estado["estado"] in {"lista", "error"}:
            break
        time.sleep(0.2)

    assert estado["estado"] == "lista"
    resumen = cliente.get(f"/api/v1/validaciones/resumen?carga_id={carga_id}").json()
    assert resumen["total_registros"] > 0


def test_estado_inferencia(cliente):
    respuesta = cliente.get("/api/v1/inferencia/status")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["ml"]["disponible"] is True
    assert datos["dl"]["disponible"] is True


def test_lista_modelos(cliente):
    respuesta = cliente.get("/api/v1/modelos")
    assert respuesta.status_code == 200
    modelos = respuesta.json()["modelos"]
    assert len(modelos) >= 2
    nombres = {m["nombre"] for m in modelos}
    assert "ml" in nombres
    assert "zeroshot-roberta" in nombres


def test_inferencia_semantica_regla_cups(cliente):
    respuesta = cliente.post(
        "/api/v1/inferencia/semantica",
        json={
            "diagnostico": "Neumonia, no especificada",
            "procedimiento": "Radiografia de torax",
            "cups_hc": "871111",
            "cups_facturado": "881332",
        },
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["clase_predicha"] == "CODIGO_NO_COINCIDE"
    assert datos["semaforo"] == "ROJO"
    assert datos["fuente"] == "regla_cups"
    assert "justificacion" in datos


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
