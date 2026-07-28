from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import obtener_sesion_bd
from app.ml.service import servicio_modelos
from app.schemas.inferencia import (
    RespuestaEstadoInferencia,
    RespuestaInferencia,
    RespuestaInferenciaSemantica,
    SolicitudInferencia,
    SolicitudInferenciaSemantica,
)

router = APIRouter()


def _manejar_inferencia(
    db: Session, request: SolicitudInferencia, mode: str
) -> RespuestaInferencia:
    try:
        return servicio_modelos.inferir_por_solicitud(
            db,
            id_validacion=request.id_validacion,
            id_detalle=request.id_detalle,
            id_atencion=request.id_atencion,
            mode=mode,
            modelo=request.modelo,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail={"error": True, "codigo": "NO_ENCONTRADO", "mensaje": str(exc)},
        ) from exc
    except (KeyError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"error": True, "codigo": "MODELO_NO_DISPONIBLE", "mensaje": str(exc)},
        ) from exc


@router.post("/ml", response_model=RespuestaInferencia)
def inferencia_ml(request: SolicitudInferencia, db: Session = Depends(obtener_sesion_bd)) -> RespuestaInferencia:
    return _manejar_inferencia(db, request, mode="ml")


@router.post("/dl", response_model=RespuestaInferencia)
def inferencia_dl(request: SolicitudInferencia, db: Session = Depends(obtener_sesion_bd)) -> RespuestaInferencia:
    return _manejar_inferencia(db, request, mode="dl")


@router.post("/semantica", response_model=RespuestaInferenciaSemantica)
def inferencia_semantica(request: SolicitudInferenciaSemantica) -> RespuestaInferenciaSemantica:
    return servicio_modelos.inferir_semantica(request)


@router.post("", response_model=RespuestaInferencia)
def inferencia_combinada(
    request: SolicitudInferencia, db: Session = Depends(obtener_sesion_bd)
) -> RespuestaInferencia:
    return _manejar_inferencia(db, request, mode="both")


@router.get("/status", response_model=RespuestaEstadoInferencia)
def inferencia_status() -> RespuestaEstadoInferencia:
    return servicio_modelos.status()
