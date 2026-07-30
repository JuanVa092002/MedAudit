import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import obtener_sesion_bd
from app.ml.service import servicio_modelos
from app.schemas.inferencia import RespuestaInferencia
from app.schemas.validacion import (
    ActualizacionValidacion,
    RegistroValidacion,
    RespuestaListaValidaciones,
    ResumenValidaciones,
)
from app.services.validaciones import (
    aplicar_actualizacion,
    calcular_total_paginas,
    convertir_a_detalle,
    convertir_a_lista,
    listar_todas_validaciones,
    listar_validaciones_servicio,
    obtener_campos_esquema,
    obtener_resumen,
    obtener_validacion_por_detalle,
    obtener_validacion_por_id,
    revalidar,
)

router = APIRouter()


ORDEN_COLUMNAS_EXPORT: list[str] = [
    # Identificadores
    "id",
    "carga_id",
    "nota_auditor",
    "id_detalle",
    "id_atencion",
    "id_prefactura",
    "id_paciente_prefactura",
    "id_paciente_atencion",
    "id_paciente_unificado",
    # Inconsistencias
    "CANTIDAD_DISCORDANTE",
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "VALIDADO",
    "DIAGNOSTICO_NO_RELACIONADO",
    "CODIGO_NO_COINCIDE",
    "alertas",
    "severidad",
    "estado_conciliacion",
    # CUPS
    "codigo_cups",
    "codigo_cups_facturado",
    "codigo_cups_unificado",
    # CIE-10
    "diagnostico_principal_cie10_atencion",
    # Justificacion y accion
    "justificacion",
    "accion_recomendada",
    # El resto
    "tipo_item",
    "descripcion",
    "cantidad_realizada",
    "fecha_registro",
    "soporte_clinico",
    "profesional_responsable",
    "descripcion_servicio_facturado",
    "cantidad_facturada",
    "valor_unitario",
    "valor_total",
    "fecha_facturacion",
    "eps",
    "fecha_atencion_atencion",
    "tipo_atencion_atencion",
    "descripcion_diagnostico_atencion",
    "medico_tratante_atencion",
    "sede_atencion",
    "eps_atencion",
    "tipo_documento_paciente",
    "edad_paciente",
    "sexo_paciente",
    "eps_paciente",
    "tipo_afiliacion_paciente",
    "ciudad_paciente",
]

CLAVES_IA_EXPORT: frozenset[str] = frozenset(
    {
        "DIAGNOSTICO_NO_RELACIONADO",
        "CODIGO_NO_COINCIDE",
        "justificacion",
        "accion_recomendada",
    }
)


def _aplicar_orden(records: list[dict], orden: list[str]) -> None:
    """Reordena las claves de cada registro segun ``orden`` (in-place)."""
    for rec in records:
        nuevo: dict = {}
        for clave in orden:
            if clave in rec:
                nuevo[clave] = rec[clave]
        for clave, valor in rec.items():
            if clave not in nuevo:
                nuevo[clave] = valor
        rec.clear()
        rec.update(nuevo)


_ALERTAS_SEVERIDAD: list[tuple[str, str]] = [
    ("NO_FACTURADO", "ALTA"),
    ("SIN_SOPORTE_CLINICO", "ALTA"),
    ("CODIGO_NO_COINCIDE", "ALTA"),
    ("CANTIDAD_DISCORDANTE", "MEDIA"),
    ("DIAGNOSTICO_NO_RELACIONADO", "MEDIA"),
]


def _sintetizar_alertas_y_severidad(records: list[dict]) -> None:
    """Reemplaza inconsistencia/descripcion_inconsistencia/alerta_principal por
    ``alertas`` (etiquetas CONSTANT_CASE separadas por ' | ' o 'CONSISTENTE') y
    recalcula ``severidad`` (la mas critica de las activas, o vacia)."""
    for rec in records:
        rec.pop("inconsistencia", None)
        rec.pop("descripcion_inconsistencia", None)
        rec.pop("alerta_principal", None)
        activas = [nombre for nombre, _ in _ALERTAS_SEVERIDAD if rec.get(nombre)]
        sevs = {sev for nombre, sev in _ALERTAS_SEVERIDAD if rec.get(nombre)}
        rec["alertas"] = " | ".join(activas) if activas else "CONSISTENTE"
        rec["severidad"] = "ALTA" if "ALTA" in sevs else ("MEDIA" if sevs else "")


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


def _construir_csv_validaciones(records: list[dict], *, incluir_ia: bool) -> StreamingResponse:
    """Serializa registros a CSV descargable con columnas ordenadas."""
    for rec in records:
        rec.pop("flags", None)

    if incluir_ia:
        servicio_modelos.enriquecer_registros_con_ia(records)

    _sintetizar_alertas_y_severidad(records)

    fieldnames = [c for c in ORDEN_COLUMNAS_EXPORT if incluir_ia or c not in CLAVES_IA_EXPORT]
    _aplicar_orden(records, fieldnames)

    filename = "validaciones_completas_ia.csv" if incluir_ia else "validaciones.csv"
    if not records:
        return StreamingResponse(
            iter([""]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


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
    incluir_ia: bool = Query(False, description="Añade predicción IA + justificación por fila"),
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

    if format == "json":
        for rec in records:
            rec.pop("flags", None)
        if incluir_ia:
            servicio_modelos.enriquecer_registros_con_ia(records)
        _sintetizar_alertas_y_severidad(records)
        fieldnames = [c for c in ORDEN_COLUMNAS_EXPORT if incluir_ia or c not in CLAVES_IA_EXPORT]
        _aplicar_orden(records, fieldnames)
        return JSONResponse(
            content={"total": len(records), "items": records},
            headers={"Content-Disposition": "attachment; filename=validaciones.json"},
        )

    return _construir_csv_validaciones(records, incluir_ia=incluir_ia)


@router.get("/export/completo")
def exportar_validaciones_completas(
    carga_id: str | None = Query(
        None,
        description="Si se omite, descarga TODAS las validaciones de la BD (todas las cargas)",
    ),
    db: Session = Depends(obtener_sesion_bd),
):
    """
    Descarga en CSV toda la data ya validada (post-ETL), con enriquecimiento IA
    forzado (`incluir_ia=true`): DIAGNOSTICO_NO_RELACIONADO, CODIGO_NO_COINCIDE,
    justificacion y accion_recomendada.
    """
    rows = listar_todas_validaciones(
        db,
        carga_id=carga_id,
        todas_cargas=carga_id is None,
    )
    records = [r.model_dump() for r in convertir_a_lista(rows)]
    return _construir_csv_validaciones(records, incluir_ia=True)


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
