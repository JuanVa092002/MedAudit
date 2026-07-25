from pydantic import BaseModel, Field


class SolicitudInferencia(BaseModel):
    id_validacion: int | None = None
    id_detalle: str | None = None
    id_atencion: str | None = None


class RespuestaAlerta(BaseModel):
    tipo: str
    severidad: str
    titulo: str
    mensaje: str
    probabilidad: float = 0.0
    modelo_usado: str
    codigo_cups: str | None = None


class RespuestaInferencia(BaseModel):
    id_atencion: str
    id_validacion: int | None = None
    resultado: str
    resumen: str
    alertas: list[RespuestaAlerta] = Field(default_factory=list)


class InfoModelo(BaseModel):
    nombre: str
    version: str
    disponible: bool
    descripcion: str = ""


class RespuestaEstadoInferencia(BaseModel):
    ml: InfoModelo
    dl: InfoModelo


class RespuestaListaModelos(BaseModel):
    modelos: list[InfoModelo]
