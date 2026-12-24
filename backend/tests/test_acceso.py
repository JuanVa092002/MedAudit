"""Sin sesión no hay datos, y una clínica nunca ve los de otra."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from app.core.database import SesionLocal
from app.main import app
from app.services import cuentas
from conftest import CLAVE_PRUEBA, iniciar_sesion_prueba

# Archivos con las columnas y formatos propios de otra clínica.
NORTE = {
    "pacientes": "Documento;Genero\nP1;H\nP2;M\n",
    "atenciones": (
        "Admision;Documento;diagnostico_principal_cie10;descripcion_diagnostico\n"
        "A1;P1;O800;Parto único espontáneo\nA2;P2;S800;Contusión de la rodilla\n"
    ),
    "historia_clinica": (
        "Admision;codigo_cups;descripcion;cantidad_realizada;soporte_clinico\n"
        "A1;735301;Asistencia del parto normal;1;Sí\nA2;890701;Consulta de urgencias;1;S\n"
    ),
    "prefactura": (
        "Admision;codigo_cups_facturado;descripcion_servicio_facturado;cantidad_facturada;valor_unitario\n"
        "A1;735301;Asistencia del parto normal;1;$ 1.500.000\nA2;890701;Consulta de urgencias;3;45.000\n"
    ),
}
COLUMNAS_NORTE = {
    "columnas": {
        "pacientes": {"id_paciente": "Documento", "sexo": "Genero"},
        "atenciones": {"id_atencion": "Admision", "id_paciente": "Documento"},
        "historia_clinica": {"id_atencion": "Admision"},
        "prefactura": {"id_atencion": "Admision"},
    }
}


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def norte(cliente):
    db = SesionLocal()
    if not cuentas.organizacion_por_slug(db, "norte"):
        cuentas.crear_organizacion(db, "norte", "Clínica del Norte")
    cuentas.guardar_ajustes(db, "norte", COLUMNAS_NORTE)
    db.close()
    otro = TestClient(app)
    iniciar_sesion_prueba(otro, "norte", "admin@norte.test")
    return otro


def _archivos(contenidos=NORTE):
    return {
        campo: (f"{campo}.csv", io.BytesIO(texto.encode("utf-8")), "text/csv")
        for campo, texto in contenidos.items()
    }


@pytest.mark.parametrize(("metodo", "ruta"), [
    ("get", "/api/v1/cargas"), ("get", "/api/v1/cargas/seed-inicial"),
    ("post", "/api/v1/cargas"), ("post", "/api/v1/cargas/unificado"),
    ("delete", "/api/v1/cargas/seed-inicial"), ("get", "/api/v1/validaciones"),
    ("get", "/api/v1/validaciones/resumen"), ("get", "/api/v1/validaciones/export"),
    ("get", "/api/v1/validaciones/export/completo"), ("get", "/api/v1/auth/yo"),
])
def test_sin_sesion_o_con_token_inventado_no_hay_datos(cliente, metodo, ruta):
    assert getattr(cliente, metodo)(ruta).status_code == 401
    falso = {"Authorization": "Bearer inventado"}
    assert getattr(cliente, metodo)(ruta, headers=falso).status_code == 401


def test_la_documentacion_de_la_api_no_es_publica(cliente):
    assert cliente.get("/openapi.json").status_code == 404
    assert cliente.get("/docs").status_code == 404


def test_clave_equivocada_y_bloqueo(cliente):
    iniciar_sesion_prueba(TestClient(app), "demo", "bloqueo@prueba.test", "auditor")
    intento = lambda clave: cliente.post(
        "/api/v1/auth/ingresar", json={"correo": "bloqueo@prueba.test", "clave": clave}
    ).status_code
    for _ in range(cuentas.MAX_INTENTOS):
        assert intento("no es esta") == 401
    assert intento(CLAVE_PRUEBA) == 401  # ni con la buena mientras dura el bloqueo


def test_salir_invalida_el_token(cliente):
    otro = TestClient(app)
    iniciar_sesion_prueba(otro, "demo", "salida@prueba.test", "auditor")
    assert otro.get("/api/v1/auth/yo").json()["rol"] == "auditor"
    assert otro.post("/api/v1/auth/salir").status_code == 204
    assert otro.get("/api/v1/auth/yo").status_code == 401


def test_la_clinica_nueva_empieza_vacia_y_sin_informe_ajeno(cliente, norte):
    assert norte.get("/api/v1/validaciones/resumen").json()["total_registros"] == 0
    assert norte.get("/api/v1/cargas").json()["total"] == 0
    assert norte.get("/api/v1/auth/yo").json()["analytics"] is False


def test_cada_clinica_solo_ve_lo_suyo(cliente, norte):
    demo = TestClient(app)
    iniciar_sesion_prueba(demo)
    antes = demo.get("/api/v1/validaciones/resumen").json()

    respuesta = norte.post("/api/v1/cargas", files=_archivos())
    assert respuesta.status_code == 202, respuesta.text
    carga = respuesta.json()["carga_id"]
    assert norte.get(f"/api/v1/cargas/{carga}").json()["estado"] == "lista"

    resumen = norte.get("/api/v1/validaciones/resumen").json()
    assert resumen["total_registros"] == 2
    # «H» es hombre en esta clínica: un parto en un hombre se marca.
    assert resumen["por_flag"]["INCOMPATIBLE_SEXO"] == 1
    assert resumen["por_flag"]["CANTIDAD_DISCORDANTE"] == 1

    # La demostración no cambió ni puede ver la carga ajena.
    assert demo.get(f"/api/v1/cargas/{carga}").status_code == 404
    assert demo.get("/api/v1/validaciones/resumen", params={"carga_id": carga}).json()["total_registros"] == 0
    assert demo.get("/api/v1/validaciones/resumen").json()["total_registros"] == antes["total_registros"]
    assert "A1" not in demo.get("/api/v1/validaciones/export/completo").text.split("\n", 2)[1]
    assert demo.delete(f"/api/v1/cargas/{carga}").status_code == 404

    # Los originales no se quedan en el servidor.
    from app.config import settings
    assert not (settings.uploads_dir / carga).exists()


def test_solo_un_administrador_borra(norte):
    auditor = TestClient(app)
    iniciar_sesion_prueba(auditor, "norte", "auditor@norte.test", "auditor")
    carga = norte.get("/api/v1/cargas").json()["items"][0]["carga_id"]
    assert auditor.delete(f"/api/v1/cargas/{carga}").status_code == 403
    assert norte.delete(f"/api/v1/cargas/{carga}").status_code == 204
    assert norte.get("/api/v1/validaciones/resumen").json()["total_registros"] == 0


def test_la_actividad_queda_registrada(norte):
    from app.models.control import Actividad

    db = SesionLocal()
    org = cuentas.organizacion_por_slug(db, "norte")
    acciones = {a.accion for a in db.query(Actividad).filter(Actividad.organizacion_id == org.id)}
    db.close()
    assert {"ingreso", "carga_subida", "carga_borrada"} <= acciones


def test_tras_un_reinicio_lo_interrumpido_no_queda_colgado(norte):
    from app.core.database import fabrica_de
    from app.models.carga import Carga
    from app.services.cargas import recuperar_interrumpidas

    db = fabrica_de("medaudit_norte")()
    db.add(Carga(id="carga-a-medias", estado="procesando", mensaje_usuario="", activa=False))
    db.commit()
    recuperar_interrumpidas(db)
    carga = db.get(Carga, "carga-a-medias")
    assert carga.estado == "error" and "Vuelve a subir" in carga.mensaje_usuario
    db.delete(carga)
    db.commit()
    db.close()


def test_borrar_una_clinica_elimina_su_base(cliente):
    from app.core.database import url_de_clinica
    from pathlib import Path
    from sqlalchemy.engine import make_url

    db = SesionLocal()
    cuentas.crear_organizacion(db, "temporal", "Temporal")
    archivo = Path(make_url(url_de_clinica("medaudit_temporal")).database)
    assert archivo.exists()
    cuentas.borrar_organizacion(db, "temporal")
    assert not archivo.exists()
    assert cuentas.organizacion_por_slug(db, "temporal") is None
    db.close()


def test_resembrar_la_demostracion_no_toca_otras_cargas(cliente):
    from app.config import settings
    from app.models.carga import Carga
    from app.models.validacion import Validacion
    from app.services.seed import resembrar_demo

    db = SesionLocal()
    db.query(Carga).update({"activa": False})  # como en producción: una sola activa
    db.add(Carga(id="carga-ajena", estado="lista", mensaje_usuario="", activa=True))
    db.commit()
    total = resembrar_demo(db, settings.seed_csv_path)
    assert db.query(Validacion).filter(Validacion.carga_id == "seed-inicial").count() == total > 3000
    assert db.query(Carga.id).filter(Carga.activa.is_(True)).scalar() == "carga-ajena"
    db.query(Carga).filter(Carga.id == "carga-ajena").delete()
    db.commit()
    db.close()
