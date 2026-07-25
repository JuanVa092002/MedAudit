import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import obtener_sesion_bd
from app.schemas.inferencia import RespuestaInferencia
from app.schemas.validacion import RegistroValidacion, RespuestaListaValidaciones, ActualizacionValidacion, ResumenValidaciones
from app.ml.service import servicio_modelos
from app.services.validaciones import (
    aplicar_actualizacion,
    obtener_resumen,
    obtener_validacion_por_detalle,
    obtener_validacion_por_id,
    listar_todas_validaciones,
    listar_validaciones_servicio,
    revalidar,
    obtener_campos_esquema,
    convertir_a_detalle,
    convertir_a_lista,
    calcular_total_paginas,
)

router = APIRouter()


def _resolver_validacion_ruta(db: Session, id_value: str):
    if id_value.isdigit():
        validacion = obtener_validacion_por_id(db, int(id_value))
        if validacion:
            return validacion
    validacion = obtener_validacion_por_detalle(db, id_value)
    if validacion:
        return validacion
    raise HTTPException(status_code=404, detail="Validación no encontrada")


@router.get("", response_model=RespuestaListaValidaciones)
def listar_validaciones(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    inconsistencia: str | None = None,
    estado_conciliacion: str | None = None,
    id_atencion: str | None = None,
    carga_id: str | None = None,
    no_facturado: bool | None = None,
    cantidad_discordante: bool | None = None,
    sin_soporte_clinico: bool | None = None,
    validado: bool | None = None,
    eps: str | None = None,
    alerta: str | None = Query(
        None,
        description="NO_FACTURADO | SIN_SOPORTE_CLINICO | CANTIDAD_DISCORDANTE | CONSISTENTE | INCONSISTENTE",
    ),
    severidad: str | None = Query(None, description="ALTA | MEDIA | NINGUNA"),
    db: Session = Depends(obtener_sesion_bd),
) -> RespuestaListaValidaciones:
    items, total = listar_validaciones_servicio(
        db,
        page=page,
        page_size=page_size,
        inconsistencia=inconsistencia,
        estado_conciliacion=estado_conciliacion,
        id_atencion=id_atencion,
        carga_id=carga_id,
        no_facturado=no_facturado,
        cantidad_discordante=cantidad_discordante,
        sin_soporte_clinico=sin_soporte_clinico,
        validado=validado,
        eps=eps,
        alerta=alerta,
        severidad=severidad,
    )
    return RespuestaListaValidaciones(
        page=page,
        page_size=page_size,
        total=total,
        total_pages=calcular_total_paginas(total, page_size),
        items=convertir_a_lista(items),
    )


@router.get("/resumen", response_model=ResumenValidaciones)
def resumen_validaciones(
    carga_id: str | None = None,
    db: Session = Depends(obtener_sesion_bd),
) -> ResumenValidaciones:
    return obtener_resumen(db, carga_id=carga_id)


@router.get("/schema")
def esquema_validaciones() -> dict:
    """Catálogo de campos para Frontend / ML / BI."""
    fields = obtener_campos_esquema()
    return {
        "fuente": "Equivalente a others/data/datos_unificados_validaciones.csv + extras API",
        "total_campos": len(fields),
        "campos": fields,
    }


@router.get("/export")
def exportar_validaciones(
    format: str = Query("csv", pattern="^(csv|json)$"),
    inconsistencia: str | None = None,
    estado_conciliacion: str | None = None,
    id_atencion: str | None = None,
    carga_id: str | None = None,
    no_facturado: bool | None = None,
    cantidad_discordante: bool | None = None,
    sin_soporte_clinico: bool | None = None,
    validado: bool | None = None,
    eps: str | None = None,
    alerta: str | None = None,
    severidad: str | None = None,
    db: Session = Depends(obtener_sesion_bd),
):
    """
    Exportación masiva para Power BI, Looker, Data Studio o notebooks ML.
    Mismos filtros que GET /validaciones, sin paginación.
    """
    rows = listar_todas_validaciones(
        db,
        inconsistencia=inconsistencia,
        estado_conciliacion=estado_conciliacion,
        id_atencion=id_atencion,
        carga_id=carga_id,
        no_facturado=no_facturado,
        cantidad_discordante=cantidad_discordante,
        sin_soporte_clinico=sin_soporte_clinico,
        validado=validado,
        eps=eps,
        alerta=alerta,
        severidad=severidad,
    )
    records = [r.model_dump() for r in convertir_a_lista(rows)]

    # Aplanar banderas anidadas para herramientas tipo Excel/BI
    for rec in records:
        flags = rec.pop("flags", {}) or {}
        rec["flags_cantidad_discordante"] = flags.get("cantidad_discordante")
        rec["flags_no_facturado"] = flags.get("no_facturado")
        rec["flags_sin_soporte_clinico"] = flags.get("sin_soporte_clinico")

    if format == "json":
        return JSONResponse(
            content={"total": len(records), "items": records},
            headers={"Content-Disposition": "attachment; filename=validaciones.json"},
        )

    if not records:
        output = io.StringIO()
        output.write("")
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=validaciones.csv"},
        )

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(records[0].keys()), extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=validaciones.csv"},
    )


@router.get("/{id}", response_model=RegistroValidacion)
def obtener_validacion(id: str, db: Session = Depends(obtener_sesion_bd)) -> RegistroValidacion:
    validacion = _resolver_validacion_ruta(db, id)
    return convertir_a_detalle(validacion)


@router.patch("/{id}", response_model=RegistroValidacion)
def actualizar_validacion(
    id: str,
    patch: ActualizacionValidacion,
    db: Session = Depends(obtener_sesion_bd),
) -> RegistroValidacion:
    validacion = _resolver_validacion_ruta(db, id)
    updated = aplicar_actualizacion(db, validacion, patch.model_dump(exclude_unset=True))
    return convertir_a_detalle(updated)


@router.post("/{id}/revalidar", response_model=RegistroValidacion)
def revalidar_validacion(id: str, db: Session = Depends(obtener_sesion_bd)) -> RegistroValidacion:
    validacion = _resolver_validacion_ruta(db, id)
    updated = revalidar(db, validacion)
    return convertir_a_detalle(updated)


@router.post("/{id}/auditar", response_model=RespuestaInferencia)
def auditar_validacion(id: str, db: Session = Depends(obtener_sesion_bd)) -> RespuestaInferencia:
    validacion = _resolver_validacion_ruta(db, id)
    return servicio_modelos.inferir_validacion(db, validacion, mode="both", save=True)
