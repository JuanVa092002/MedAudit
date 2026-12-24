"""El resumen sin carga_id usa solo la carga activa; sumar todas es opt-in."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.core.database import SesionLocal, inicializar_bd
from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.validaciones import obtener_resumen


def _limpiar(db: Session) -> None:
    db.query(Validacion).delete()
    db.query(Carga).delete()
    db.commit()


@pytest.fixture()
def db() -> Session:
    inicializar_bd()
    session = SesionLocal()
    _limpiar(session)
    try:
        yield session
    finally:
        _limpiar(session)
        session.close()


def _carga(db: Session, carga_id: str, activa: bool) -> None:
    db.add(
        Carga(
            id=carga_id,
            estado="lista",
            progreso=100,
            mensaje_usuario="test",
            ia_estado="pendiente",
            activa=activa,
        )
    )
    db.commit()


def _fila(db: Session, carga_id: str, id_atencion: str) -> None:
    db.add(
        Validacion(
            carga_id=carga_id,
            id_atencion=id_atencion,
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
    )
    db.commit()


def _dos_cargas(db: Session) -> None:
    _carga(db, "carga-vieja", activa=False)
    _carga(db, "carga-nueva", activa=True)
    for i in range(2):
        _fila(db, "carga-vieja", f"V-{i}")
    for i in range(3):
        _fila(db, "carga-nueva", f"N-{i}")


def test_resumen_sin_carga_usa_solo_la_activa(db: Session):
    _dos_cargas(db)

    resumen = obtener_resumen(db)

    assert resumen.total_registros == 3
    assert resumen.carga_activa == "carga-nueva"


def test_resumen_todas_cargas_suma_todo(db: Session):
    _dos_cargas(db)

    resumen = obtener_resumen(db, todas_cargas=True)

    assert resumen.total_registros == 5


def test_resumen_con_carga_id_no_cambia(db: Session):
    _dos_cargas(db)

    resumen = obtener_resumen(db, "carga-vieja")

    assert resumen.total_registros == 2
    assert resumen.carga_activa == "carga-vieja"


def test_resumen_sin_carga_activa_no_suma_todas(db: Session):
    _carga(db, "carga-vieja", activa=False)
    _fila(db, "carga-vieja", "V-0")

    resumen = obtener_resumen(db)

    assert resumen.total_registros == 0
    assert resumen.carga_activa is None
