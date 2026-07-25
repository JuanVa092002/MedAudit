from pydantic import BaseModel


class RespuestaSalud(BaseModel):
    status: str
    version: str


class RespuestaMeta(BaseModel):
    version: str
    carga_activa: str | None
    total_validaciones: int
    modelos: dict[str, str]
