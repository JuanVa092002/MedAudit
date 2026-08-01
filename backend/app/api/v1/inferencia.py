from fastapi import APIRouter

from app.ml.service import servicio_modelos
from app.schemas.inferencia import RespuestaEstadoInferencia

router = APIRouter()


@router.get("/status", response_model=RespuestaEstadoInferencia)
def inferencia_status() -> RespuestaEstadoInferencia:
    return servicio_modelos.status()
