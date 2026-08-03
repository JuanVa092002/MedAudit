from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, field_serializer

EstadoCarga = Literal["recibida", "procesando", "lista", "error"]
EstadoIaCarga = Literal["pendiente", "procesando", "lista", "error"]


def _a_iso_utc(value: datetime | None) -> str | None:
    """Emite siempre ISO-8601 en UTC con sufijo Z (contrato para Mode A en frontend)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    else:
        value = value.astimezone(UTC)
    return value.isoformat().replace("+00:00", "Z")


class RespuestaCarga(BaseModel):
    carga_id: str
    estado: EstadoCarga
    mensaje_usuario: str
    progreso: int = 0
    activa: bool = False
    ia_estado: EstadoIaCarga = "pendiente"
    ia_mensaje: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}

    @field_serializer("created_at", "updated_at")
    def serialize_datetimes(self, value: datetime | None) -> str | None:
        return _a_iso_utc(value)


class RespuestaListaCargas(BaseModel):
    items: list[RespuestaCarga]
    total: int


class RespuestaErrorCarga(BaseModel):
    carga_id: str
    estado: Literal["error"] = "error"
    mensaje_usuario: str
    detalle_tecnico: str | None = None
