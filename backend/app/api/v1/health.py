from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.core.database import obtener_sesion_bd
from app.schemas.health import RespuestaSalud, RespuestaMeta
from app.ml.service import servicio_modelos
from app.services.validaciones import obtener_id_carga_activa, obtener_resumen

router = APIRouter()


@router.get("/health", response_model=RespuestaSalud)
def health() -> RespuestaSalud:
    return RespuestaSalud(status="ok", version=settings.app_version)


@router.get("/meta", response_model=RespuestaMeta)
def meta(db: Session = Depends(obtener_sesion_bd)) -> RespuestaMeta:
    resumen = obtener_resumen(db)
    status = servicio_modelos.status()
    return RespuestaMeta(
        version=settings.app_version,
        carga_activa=resumen.carga_activa,
        total_validaciones=resumen.total_registros,
        modelos={
            "ml": status.ml.version,
            "dl": status.dl.version,
        },
    )
