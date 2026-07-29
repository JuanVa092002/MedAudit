"""Schemas del endpoint de codificación clínica automática (DL)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SolicitudCodificacion(BaseModel):
    descripcion: str = Field(..., min_length=2, max_length=500, description="Descripción libre del procedimiento o diagnóstico")
    modelo: Literal["textcnn", "bert"] = Field("bert", description="Modelo DL a usar")


class ClaseProbabilidad(BaseModel):
    clase: str
    probabilidad: float


class RespuestaCodificacion(BaseModel):
    modelo: str
    tarea: str
    clase_predicha: str
    confianza: float
    top_k: list[ClaseProbabilidad]
    artefacto: str
