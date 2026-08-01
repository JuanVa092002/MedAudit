from pydantic import BaseModel


class InfoModelo(BaseModel):
    nombre: str
    version: str
    disponible: bool
    descripcion: str = ""


class RespuestaEstadoInferencia(BaseModel):
    ml: InfoModelo
    dl: InfoModelo
