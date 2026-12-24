import csv
import json
from tempfile import SpooledTemporaryFile

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.acceso import obtener_bd, obtener_control, usuario_actual
from app.models.control import Usuario
from app.schemas.validacion import (
    RespuestaListaValidaciones,
    ResumenValidaciones,
)
from app.services import cuentas
from app.services.validaciones import (
    calcular_total_paginas,
    convertir_a_lista,
    iterar_validaciones,
    listar_validaciones_servicio,
    obtener_resumen,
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
    "INCOMPATIBLE_SEXO",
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
    "advertencia_codigo",
    "valor_estimado",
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
    ("INCOMPATIBLE_SEXO", "ALTA"),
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
        description=(
            "NO_FACTURADO | SIN_SOPORTE_CLINICO | CANTIDAD_DISCORDANTE | "
            "DIAGNOSTICO_NO_RELACIONADO | CODIGO_NO_COINCIDE | CONSISTENTE | INCONSISTENTE"
        ),
    ),
    severidad: str | None = Query(None, description="ALTA | MEDIA | NINGUNA"),
    db: Session = Depends(obtener_bd),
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
    carga_id: str | None = Query(
        None,
        description="Si se indica, limita a esa carga. Si se omite, usa la carga activa.",
    ),
    todas_cargas: bool = Query(
        False,
        description="Con true y sin carga_id, agrega KPIs de TODAS las cargas.",
    ),
    db: Session = Depends(obtener_bd),
) -> ResumenValidaciones:
    return obtener_resumen(db, carga_id=carga_id, todas_cargas=todas_cargas)


def _preparar_registros_export(records: list[dict]) -> None:
    """Usa flags ya persistidos en BD; sintetiza alertas/severidad para CSV/JSON."""
    for rec in records:
        rec.pop("flags", None)
        # Compatibilidad: list schema usa alertas; export prioriza síntesis desde binarios.
        if "DIAGNOSTICO_NO_RELACIONADO" not in rec:
            rec["DIAGNOSTICO_NO_RELACIONADO"] = 0
        if "CODIGO_NO_COINCIDE" not in rec:
            rec["CODIGO_NO_COINCIDE"] = 0
        rec.setdefault("INCOMPATIBLE_SEXO", 0)
    _sintetizar_alertas_y_severidad(records)
    _aplicar_orden(records, ORDEN_COLUMNAS_EXPORT)


def _descarga(lotes, formato: str, nombre: str) -> tuple[StreamingResponse, int]:
    """Escribe el archivo por lotes en disco temporal y lo entrega por partes.

    Así una auditoría de cien mil líneas no ocupa la memoria entera. Los flags
    ya vienen persistidos tras el ETL + pairwise; aquí no se re-infieren.
    """
    archivo = SpooledTemporaryFile(max_size=5_000_000, mode="w+", encoding="utf-8", newline="")
    total = 0
    if formato == "json":
        archivo.write('{"items": [')
    for filas in lotes:
        modo = "json" if formato == "json" else "python"
        records = [r.model_dump(mode=modo) for r in convertir_a_lista(filas)]
        _preparar_registros_export(records)
        if formato == "json":
            for numero, record in enumerate(records, start=total):
                archivo.write(("," if numero else "") + json.dumps(record, ensure_ascii=False))
        else:
            escritor = csv.DictWriter(
                archivo, fieldnames=ORDEN_COLUMNAS_EXPORT, extrasaction="ignore"
            )
            if not total:
                escritor.writeheader()
            escritor.writerows(records)
        total += len(records)
    if formato == "json":
        archivo.write(f'], "total": {total}}}')
    archivo.seek(0)

    def partes():
        with archivo:
            while trozo := archivo.read(1_000_000):
                yield trozo

    tipo = "application/json" if formato == "json" else "text/csv; charset=utf-8"
    cabeceras = {"Content-Disposition": f"attachment; filename={nombre}"}
    return StreamingResponse(partes(), media_type=tipo, headers=cabeceras), total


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
    db: Session = Depends(obtener_bd),
    usuario: Usuario = Depends(usuario_actual),
    control: Session = Depends(obtener_control),
):
    """
    Exportación masiva para Power BI, Looker, Data Studio o notebooks ML.
    Mismos filtros que GET /validaciones, sin paginación. Lee flags ya
    persistidos (DIAG determinístico + CODIGO exacto/pairwise).
    """
    lotes = iterar_validaciones(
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
    nombre = "validaciones.json" if format == "json" else "validaciones_completas_ia.csv"
    respuesta, total = _descarga(lotes, format, nombre)
    cuentas.registrar(control, "descarga", usuario=usuario, detalle=f"{total} registros ({format})")
    return respuesta


@router.get("/export/completo")
def exportar_validaciones_completas(
    carga_id: str | None = Query(
        None,
        description="Si se omite, descarga TODAS las validaciones de la BD (todas las cargas)",
    ),
    db: Session = Depends(obtener_bd),
    usuario: Usuario = Depends(usuario_actual),
    control: Session = Depends(obtener_control),
):
    """
    Descarga en CSV toda la data ya validada (post-ETL), con flags persistidos:
    DIAGNOSTICO_NO_RELACIONADO, CODIGO_NO_COINCIDE, justificacion y
    accion_recomendada.
    """
    lotes = iterar_validaciones(db, carga_id=carga_id, todas_cargas=carga_id is None)
    respuesta, total = _descarga(lotes, "csv", "validaciones_completas_ia.csv")
    cuentas.registrar(control, "descarga", usuario=usuario, detalle=f"{total} registros (completo)")
    return respuesta
