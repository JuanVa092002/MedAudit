from pydantic import BaseModel, Field


class SolicitudInferencia(BaseModel):
    id_validacion: int | None = None
    id_detalle: str | None = None
    id_atencion: str | None = None
    modelo: str | None = None


class SolicitudInferenciaSemantica(BaseModel):
    diagnostico: str
    procedimiento: str
    cups_hc: str | None = None
    cups_facturado: str | None = None
    cie10: str | None = None


class RespuestaAlerta(BaseModel):
    tipo: str
    severidad: str
    titulo: str
    mensaje: str
    probabilidad: float = 0.0
    modelo_usado: str
    codigo_cups: str | None = None
    similitud: float | None = None


class RespuestaInferencia(BaseModel):
    id_atencion: str
    id_validacion: int | None = None
    resultado: str
    resumen: str
    alertas: list[RespuestaAlerta] = Field(default_factory=list)


class RespuestaInferenciaSemantica(BaseModel):
    clase_predicha: str
    confianza: float
    semaforo: str
    fuente: str
    justificacion: str
    accion_recomendada: str = ""
    scores: dict[str, float] | None = None
    modelo_usado: str = ""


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
