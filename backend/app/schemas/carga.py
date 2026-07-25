from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


EstadoCarga = Literal["recibida", "procesando", "lista", "error"]


class RespuestaCarga(BaseModel):
    carga_id: str
    estado: EstadoCarga
    mensaje_usuario: str
    progreso: int = 0
    activa: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class RespuestaListaCargas(BaseModel):
    items: list[RespuestaCarga]
    total: int


class RespuestaErrorCarga(BaseModel):
    carga_id: str
    estado: Literal["error"] = "error"
    mensaje_usuario: str
    detalle_tecnico: str | None = None
