"""Persistencia de flags determinísticos + filtros de listado/resumen."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.core.database import SesionLocal, inicializar_bd
from app.ml.retrieval_cups.compositor import Decision
from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.enriquecimiento import (
    aplicar_flags_deterministicos,
    enriquecer_pairwise_carga,
)
from app.services.validaciones import listar_validaciones_servicio, obtener_resumen


@pytest.fixture()
def db() -> Session:
    inicializar_bd()
    session = SesionLocal()
    try:
        session.query(Validacion).delete()
        session.query(Carga).delete()
        session.commit()
        yield session
    finally:
        session.query(Validacion).delete()
        session.query(Carga).delete()
        session.commit()
        session.close()


def _carga(db: Session, carga_id: str = "carga-test") -> Carga:
    c = Carga(
        id=carga_id,
        estado="lista",
        progreso=100,
        mensaje_usuario="test",
        ia_estado="pendiente",
        activa=True,
    )
    db.add(c)
    db.commit()
    return c


def _fila(db: Session, carga_id: str, **kw) -> Validacion:
    defaults = dict(
        carga_id=carga_id,
        id_atencion="ATN-1",
        estado_conciliacion="COINCIDE",
        inconsistencia="NO",
        cantidad_discordante=False,
        no_facturado=False,
        sin_soporte_clinico=False,
        diagnostico_no_relacionado=False,
        codigo_no_coincide=False,
        validado=True,
        codigo_cups="391201",
        codigo_cups_facturado="391201",
        descripcion="Angioplastia coronaria",
        descripcion_servicio_facturado="Angioplastia coronaria",
        descripcion_diagnostico_atencion="Infarto agudo del miocardio",
        diagnostico_principal_cie10_atencion="I21",
        cantidad_realizada=1,
        cantidad_facturada=1,
    )
    defaults.update(kw)
    v = Validacion(**defaults)
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def test_flags_deterministicos_diag_y_codigo_exacto(db: Session):
    _carga(db)
    _fila(
        db,
        "carga-test",
        codigo_cups="111111",
        codigo_cups_facturado="222222",
        descripcion_diagnostico_atencion="Consulta por resfriado comun",
        diagnostico_principal_cie10_atencion="J00",
        descripcion_servicio_facturado="Artroscopia de rodilla",
        descripcion="Artroscopia de rodilla",
    )
    pendientes = aplicar_flags_deterministicos(db, "carga-test")
    db.commit()

    v = db.query(Validacion).filter(Validacion.carga_id == "carga-test").one()
    assert v.codigo_no_coincide is True
    # Con CUPS distintos no hay candidato pairwise.
    assert pendientes == 0
    assert v.justificacion
    assert v.validado is False


def test_diag_persistido_sin_esperar_pairwise(db: Session, monkeypatch):
    """DIAG se materializa en el paso determinístico, antes del pairwise."""
    _carga(db)
    _fila(
        db,
        "carga-test",
        codigo_cups="890201",
        codigo_cups_facturado="890201",
        descripcion="Consulta de medicina general",
        descripcion_servicio_facturado="Consulta de medicina general",
        descripcion_diagnostico_atencion="Fractura de femur",
        diagnostico_principal_cie10_atencion="S72",
    )

    # Pairwise no debe correr aún.
    called = {"n": 0}

    def _boom(*_a, **_k):
        called["n"] += 1
        raise AssertionError("pairwise no debería ejecutarse aquí")

    monkeypatch.setattr("app.ml.service.decidir", _boom)

    aplicar_flags_deterministicos(db, "carga-test")
    db.commit()
    assert called["n"] == 0

    v = db.query(Validacion).one()
    # Puede o no disparar DIAG según knowledge; lo importante es que el campo
    # quedó escrito (0 o 1) y el resumen lo expone.
    assert isinstance(v.diagnostico_no_relacionado, bool)
    resumen = obtener_resumen(db, "carga-test")
    assert "DIAGNOSTICO_NO_RELACIONADO" in resumen.por_flag
    assert resumen.por_flag["DIAGNOSTICO_NO_RELACIONADO"] == int(v.diagnostico_no_relacionado)


def test_filtro_alerta_codigo_y_diag(db: Session):
    _carga(db)
    _fila(db, "carga-test", id_atencion="A1", codigo_no_coincide=True, validado=False)
    _fila(
        db,
        "carga-test",
        id_atencion="A2",
        diagnostico_no_relacionado=True,
        validado=False,
        codigo_cups="1",
        codigo_cups_facturado="1",
    )
    _fila(db, "carga-test", id_atencion="A3")

    items, total = listar_validaciones_servicio(
        db, carga_id="carga-test", alerta="CODIGO_NO_COINCIDE"
    )
    assert total == 1
    assert items[0].codigo_no_coincide is True

    items, total = listar_validaciones_servicio(
        db, carga_id="carga-test", alerta="DIAGNOSTICO_NO_RELACIONADO"
    )
    assert total == 1
    assert items[0].diagnostico_no_relacionado is True


def test_pairwise_persiste_y_marca_ia_lista(db: Session, monkeypatch):
    from app.ml.service import servicio_modelos

    _carga(db)
    _fila(
        db,
        "carga-test",
        codigo_cups="391201",
        codigo_cups_facturado="391201",
        descripcion="Texto clinico de angioplastia con stent liberador",
    )

    def _decidir(texto, cups_fact, catalogo, modelo, tokenizer, **kw):
        return Decision(
            codigo_no_coincide=1,
            justificacion="Mismatch semantico de prueba.",
            accion_recomendada="revisar",
        )

    monkeypatch.setattr("app.ml.service.decidir", _decidir)
    monkeypatch.setattr(servicio_modelos, "_pairwise_model", object())
    monkeypatch.setattr(servicio_modelos, "_pairwise_tokenizer", object())
    monkeypatch.setattr(servicio_modelos, "_catalogo_cups", {})

    aplicar_flags_deterministicos(db, "carga-test")
    db.commit()
    enriquecer_pairwise_carga(db, "carga-test")

    v = db.query(Validacion).one()
    assert v.codigo_no_coincide is True
    assert "Mismatch semantico" in (v.justificacion or "")

    carga = db.query(Carga).one()
    assert carga.ia_estado == "lista"

    resumen = obtener_resumen(db, "carga-test")
    assert resumen.por_flag["CODIGO_NO_COINCIDE"] == 1
