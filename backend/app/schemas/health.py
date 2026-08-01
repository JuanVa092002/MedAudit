from pydantic import BaseModel


class RespuestaSalud(BaseModel):
    status: str
    version: str
