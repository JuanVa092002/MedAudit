from fastapi import APIRouter

from app.schemas.inferencia import RespuestaListaModelos
from app.ml.service import servicio_modelos

router = APIRouter()


@router.get("", response_model=RespuestaListaModelos)
def listar_modelos() -> RespuestaListaModelos:
    return servicio_modelos.list_modelos()
