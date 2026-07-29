"""Endpoint de codificación clínica automática (tarea DL del capstone)."""

from fastapi import APIRouter, HTTPException

from app.ml.codificacion.servicio import ServicioCodificacion
from app.schemas.codificacion import RespuestaCodificacion, SolicitudCodificacion

router = APIRouter()

servicio = ServicioCodificacion()


@router.post("/predecir", response_model=RespuestaCodificacion)
def predecir_codificacion(request: SolicitudCodificacion) -> RespuestaCodificacion:
    if not servicio.disponible:
        raise HTTPException(
            status_code=503,
            detail={
                "error": True,
                "codigo": "ARTEFACTOS_NO_ENTRENADOS",
                "mensaje": "Entrene los modelos con: "
                "uv run python -m app.ml.codificacion.entrenar --tarea grupo_cups",
            },
        )
    try:
        return servicio.predecir(request.descripcion, modelo=request.modelo)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"error": True, "codigo": "MODELO_NO_DISPONIBLE", "mensaje": str(exc)}) from exc
