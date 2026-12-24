"""Consultas y transformaciones sobre validaciones (dashboard, export)."""

from __future__ import annotations

import math

from sqlalchemy import false, func, or_
from sqlalchemy.orm import Session

from app.models.carga import Carga
from app.models.validacion import Validacion
from app.schemas.validacion import RegistroValidacion, RespuestaBanderas, ResumenValidaciones

_ALERTAS_SEVERIDAD: list[tuple[str, str]] = [
    ("NO_FACTURADO", "ALTA"),
    ("SIN_SOPORTE_CLINICO", "ALTA"),
    ("CODIGO_NO_COINCIDE", "MEDIA"),
    ("CANTIDAD_DISCORDANTE", "MEDIA"),
    ("DIAGNOSTICO_NO_RELACIONADO", "MEDIA"),
]


def _flags_activos(v: Validacion) -> list[str]:
    mapa = {
        "NO_FACTURADO": v.no_facturado,
        "SIN_SOPORTE_CLINICO": v.sin_soporte_clinico,
        "CODIGO_NO_COINCIDE": v.codigo_no_coincide,
        "CANTIDAD_DISCORDANTE": v.cantidad_discordante,
        "DIAGNOSTICO_NO_RELACIONADO": v.diagnostico_no_relacionado,
    }
    return [nombre for nombre, _sev in _ALERTAS_SEVERIDAD if mapa[nombre]]


def derivar_alerta_y_severidad(v: Validacion) -> tuple[str | None, str | None, str]:
    """Mapea banderas a alerta principal, severidad y cadena multi-label ``alertas``."""
    activas = _flags_activos(v)
    if not activas:
        if v.validado and v.inconsistencia == "NO":
            return "CONSISTENTE", "NINGUNA", "CONSISTENTE"
        if v.inconsistencia == "SI":
            return "INCONSISTENTE", "MEDIA", "INCONSISTENTE"
        return "CONSISTENTE", "NINGUNA", "CONSISTENTE"

    sevs = {sev for nombre, sev in _ALERTAS_SEVERIDAD if nombre in activas}
    severidad = "ALTA" if "ALTA" in sevs else "MEDIA"
    return activas[0], severidad, " | ".join(activas)


def _a_registro(v: Validacion) -> RegistroValidacion:
    alerta, severidad, alertas = derivar_alerta_y_severidad(v)
    return RegistroValidacion(
        id=v.id,
        carga_id=v.carga_id,
        nota_auditor=v.nota_auditor,
        CANTIDAD_DISCORDANTE=int(v.cantidad_discordante),
        NO_FACTURADO=int(v.no_facturado),
        SIN_SOPORTE_CLINICO=int(v.sin_soporte_clinico),
        DIAGNOSTICO_NO_RELACIONADO=int(v.diagnostico_no_relacionado),
        CODIGO_NO_COINCIDE=int(v.codigo_no_coincide),
        VALIDADO=int(v.validado),
        justificacion=v.justificacion,
        accion_recomendada=v.accion_recomendada,
        flags=RespuestaBanderas(
            cantidad_discordante=v.cantidad_discordante,
            no_facturado=v.no_facturado,
            sin_soporte_clinico=v.sin_soporte_clinico,
            diagnostico_no_relacionado=v.diagnostico_no_relacionado,
            codigo_no_coincide=v.codigo_no_coincide,
        ),
        id_detalle=v.id_detalle,
        id_atencion=v.id_atencion,
        tipo_item=v.tipo_item,
        codigo_cups=v.codigo_cups,
        descripcion=v.descripcion,
        cantidad_realizada=v.cantidad_realizada,
        fecha_registro=v.fecha_registro,
        soporte_clinico=v.soporte_clinico,
        profesional_responsable=v.profesional_responsable,
        id_prefactura=v.id_prefactura,
        id_paciente_prefactura=v.id_paciente_prefactura,
        codigo_cups_facturado=v.codigo_cups_facturado,
        descripcion_servicio_facturado=v.descripcion_servicio_facturado,
        cantidad_facturada=v.cantidad_facturada,
        valor_unitario=v.valor_unitario,
        valor_total=v.valor_total,
        fecha_facturacion=v.fecha_facturacion,
        eps=v.eps,
        codigo_cups_unificado=v.codigo_cups_unificado,
        estado_conciliacion=v.estado_conciliacion,
        inconsistencia=v.inconsistencia,
        descripcion_inconsistencia=v.descripcion_inconsistencia,
        id_paciente_atencion=v.id_paciente_atencion,
        fecha_atencion_atencion=v.fecha_atencion_atencion,
        tipo_atencion_atencion=v.tipo_atencion_atencion,
        diagnostico_principal_cie10_atencion=v.diagnostico_principal_cie10_atencion,
        descripcion_diagnostico_atencion=v.descripcion_diagnostico_atencion,
        medico_tratante_atencion=v.medico_tratante_atencion,
        sede_atencion=v.sede_atencion,
        eps_atencion=v.eps_atencion,
        id_paciente_unificado=v.id_paciente_unificado,
        tipo_documento_paciente=v.tipo_documento_paciente,
        edad_paciente=v.edad_paciente,
        sexo_paciente=v.sexo_paciente,
        eps_paciente=v.eps_paciente,
        tipo_afiliacion_paciente=v.tipo_afiliacion_paciente,
        ciudad_paciente=v.ciudad_paciente,
        alerta_principal=alerta,
        alertas=alertas,
        severidad=severidad,
    )


def obtener_id_carga_activa(db: Session) -> str | None:
    carga = db.query(Carga).filter(Carga.activa.is_(True)).first()
    return carga.id if carga else None


def _tiene_alguna_inconsistencia():
    return or_(
        Validacion.no_facturado.is_(True),
        Validacion.sin_soporte_clinico.is_(True),
        Validacion.cantidad_discordante.is_(True),
        Validacion.diagnostico_no_relacionado.is_(True),
        Validacion.codigo_no_coincide.is_(True),
        Validacion.inconsistencia == "SI",
    )


def _consulta_base(
    db: Session,
    *,
    inconsistencia: str | None = None,
    estado_conciliacion: str | None = None,
    id_atencion: str | None = None,
    carga_id: str | None = None,
    todas_cargas: bool = False,
    no_facturado: bool | None = None,
    cantidad_discordante: bool | None = None,
    sin_soporte_clinico: bool | None = None,
    validado: bool | None = None,
    eps: str | None = None,
    alerta: str | None = None,
    severidad: str | None = None,
):
    consulta = db.query(Validacion)
    if carga_id:
        consulta = consulta.filter(Validacion.carga_id == carga_id)
    elif not todas_cargas:
        activa = obtener_id_carga_activa(db)
        if activa:
            consulta = consulta.filter(Validacion.carga_id == activa)
    if inconsistencia:
        consulta = consulta.filter(Validacion.inconsistencia == inconsistencia)
    if estado_conciliacion:
        consulta = consulta.filter(Validacion.estado_conciliacion == estado_conciliacion)
    if id_atencion:
        consulta = consulta.filter(Validacion.id_atencion == id_atencion)
    if no_facturado is not None:
        consulta = consulta.filter(Validacion.no_facturado.is_(no_facturado))
    if cantidad_discordante is not None:
        consulta = consulta.filter(Validacion.cantidad_discordante.is_(cantidad_discordante))
    if sin_soporte_clinico is not None:
        consulta = consulta.filter(Validacion.sin_soporte_clinico.is_(sin_soporte_clinico))
    if validado is not None:
        consulta = consulta.filter(Validacion.validado.is_(validado))
    if eps:
        consulta = consulta.filter(
            or_(Validacion.eps_paciente == eps, Validacion.eps == eps, Validacion.eps_atencion == eps)
        )
    if alerta:
        alerta_u = alerta.upper()
        if alerta_u == "NO_FACTURADO":
            consulta = consulta.filter(Validacion.no_facturado.is_(True))
        elif alerta_u == "SIN_SOPORTE_CLINICO":
            consulta = consulta.filter(Validacion.sin_soporte_clinico.is_(True))
        elif alerta_u == "CANTIDAD_DISCORDANTE":
            consulta = consulta.filter(Validacion.cantidad_discordante.is_(True))
        elif alerta_u == "DIAGNOSTICO_NO_RELACIONADO":
            consulta = consulta.filter(Validacion.diagnostico_no_relacionado.is_(True))
        elif alerta_u == "CODIGO_NO_COINCIDE":
            consulta = consulta.filter(Validacion.codigo_no_coincide.is_(True))
        elif alerta_u == "CONSISTENTE":
            consulta = consulta.filter(
                Validacion.validado.is_(True),
                Validacion.inconsistencia == "NO",
                Validacion.diagnostico_no_relacionado.is_(False),
                Validacion.codigo_no_coincide.is_(False),
                Validacion.no_facturado.is_(False),
                Validacion.sin_soporte_clinico.is_(False),
                Validacion.cantidad_discordante.is_(False),
            )
        elif alerta_u == "INCONSISTENTE":
            consulta = consulta.filter(_tiene_alguna_inconsistencia())
    if severidad:
        sev = severidad.upper()
        if sev == "ALTA":
            consulta = consulta.filter(
                or_(
                    Validacion.no_facturado.is_(True),
                    Validacion.sin_soporte_clinico.is_(True),
                )
            )
        elif sev == "MEDIA":
            consulta = consulta.filter(
                or_(
                    Validacion.cantidad_discordante.is_(True),
                    Validacion.diagnostico_no_relacionado.is_(True),
                    Validacion.codigo_no_coincide.is_(True),
                ),
                Validacion.no_facturado.is_(False),
                Validacion.sin_soporte_clinico.is_(False),
            )
        elif sev == "NINGUNA":
            consulta = consulta.filter(
                Validacion.validado.is_(True),
                Validacion.inconsistencia == "NO",
                Validacion.diagnostico_no_relacionado.is_(False),
                Validacion.codigo_no_coincide.is_(False),
                Validacion.no_facturado.is_(False),
                Validacion.sin_soporte_clinico.is_(False),
                Validacion.cantidad_discordante.is_(False),
            )
    return consulta


def listar_validaciones_servicio(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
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
) -> tuple[list[Validacion], int]:
    consulta = _consulta_base(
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
    total = consulta.count()
    items = (
        consulta.order_by(Validacion.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def listar_todas_validaciones(
    db: Session,
    *,
    inconsistencia: str | None = None,
    estado_conciliacion: str | None = None,
    id_atencion: str | None = None,
    carga_id: str | None = None,
    todas_cargas: bool = False,
    no_facturado: bool | None = None,
    cantidad_discordante: bool | None = None,
    sin_soporte_clinico: bool | None = None,
    validado: bool | None = None,
    eps: str | None = None,
    alerta: str | None = None,
    severidad: str | None = None,
) -> list[Validacion]:
    return (
        _consulta_base(
            db,
            inconsistencia=inconsistencia,
            estado_conciliacion=estado_conciliacion,
            id_atencion=id_atencion,
            carga_id=carga_id,
            todas_cargas=todas_cargas,
            no_facturado=no_facturado,
            cantidad_discordante=cantidad_discordante,
            sin_soporte_clinico=sin_soporte_clinico,
            validado=validado,
            eps=eps,
            alerta=alerta,
            severidad=severidad,
        )
        .order_by(Validacion.id)
        .all()
    )


def obtener_resumen(
    db: Session, carga_id: str | None = None, todas_cargas: bool = False
) -> ResumenValidaciones:
    """KPIs de validaciones.

    - Con ``carga_id``: solo esa carga.
    - Sin ``carga_id`` (por defecto): solo la carga activa.
    - Sin ``carga_id`` y ``todas_cargas=True``: suma de todas las cargas.
    """
    consulta = db.query(Validacion)
    activa = carga_id or obtener_id_carga_activa(db)
    if carga_id:
        consulta = consulta.filter(Validacion.carga_id == carga_id)
    elif not todas_cargas:
        if activa:
            consulta = consulta.filter(Validacion.carga_id == activa)
        else:
            # Sin carga activa no hay nada que mostrar: nunca sumar todas.
            consulta = consulta.filter(false())

    total = consulta.count()
    inconsistencias = consulta.filter(_tiene_alguna_inconsistencia()).count()
    validados = consulta.filter(Validacion.validado.is_(True)).count()
    total_atenciones = consulta.with_entities(func.count(func.distinct(Validacion.id_atencion))).scalar() or 0

    atenciones_con_alerta = (
        consulta.filter(_tiene_alguna_inconsistencia())
        .with_entities(func.count(func.distinct(Validacion.id_atencion)))
        .scalar()
        or 0
    )

    por_estado = dict(
        consulta.with_entities(Validacion.estado_conciliacion, func.count())
        .group_by(Validacion.estado_conciliacion)
        .all()
    )
    por_flag = {
        "NO_FACTURADO": consulta.filter(Validacion.no_facturado.is_(True)).count(),
        "SIN_SOPORTE_CLINICO": consulta.filter(Validacion.sin_soporte_clinico.is_(True)).count(),
        "CANTIDAD_DISCORDANTE": consulta.filter(Validacion.cantidad_discordante.is_(True)).count(),
        "DIAGNOSTICO_NO_RELACIONADO": consulta.filter(
            Validacion.diagnostico_no_relacionado.is_(True)
        ).count(),
        "CODIGO_NO_COINCIDE": consulta.filter(Validacion.codigo_no_coincide.is_(True)).count(),
    }

    consistentes = consulta.filter(
        Validacion.validado.is_(True),
        Validacion.inconsistencia == "NO",
        Validacion.diagnostico_no_relacionado.is_(False),
        Validacion.codigo_no_coincide.is_(False),
        Validacion.no_facturado.is_(False),
        Validacion.sin_soporte_clinico.is_(False),
        Validacion.cantidad_discordante.is_(False),
    ).count()

    por_alerta = {
        "NO_FACTURADO": por_flag["NO_FACTURADO"],
        "SIN_SOPORTE_CLINICO": por_flag["SIN_SOPORTE_CLINICO"],
        "CANTIDAD_DISCORDANTE": por_flag["CANTIDAD_DISCORDANTE"],
        "DIAGNOSTICO_NO_RELACIONADO": por_flag["DIAGNOSTICO_NO_RELACIONADO"],
        "CODIGO_NO_COINCIDE": por_flag["CODIGO_NO_COINCIDE"],
        "CONSISTENTE": consistentes,
    }
    por_severidad = {
        "ALTA": consulta.filter(
            or_(
                Validacion.no_facturado.is_(True),
                Validacion.sin_soporte_clinico.is_(True),
            )
        ).count(),
        "MEDIA": consulta.filter(
            or_(
                Validacion.cantidad_discordante.is_(True),
                Validacion.diagnostico_no_relacionado.is_(True),
                Validacion.codigo_no_coincide.is_(True),
            ),
            Validacion.no_facturado.is_(False),
            Validacion.sin_soporte_clinico.is_(False),
        ).count(),
        "NINGUNA": consistentes,
    }

    por_eps_filas = (
        consulta.with_entities(Validacion.eps_paciente, func.count())
        .group_by(Validacion.eps_paciente)
        .all()
    )
    por_eps = {str(k) if k is not None else "SIN_EPS": int(v) for k, v in por_eps_filas}

    valor_inconsistencias = (
        consulta.filter(_tiene_alguna_inconsistencia())
        .with_entities(func.coalesce(func.sum(Validacion.valor_total), 0.0))
        .scalar()
        or 0.0
    )

    return ResumenValidaciones(
        total_registros=total,
        total_atenciones=int(total_atenciones),
        total_inconsistencias=inconsistencias,
        total_atenciones_con_alerta=int(atenciones_con_alerta),
        pct_validado=round((validados / total * 100) if total else 0.0, 1),
        valor_inconsistencias=float(valor_inconsistencias),
        carga_activa=activa,
        por_estado=por_estado,
        por_flag=por_flag,
        por_alerta=por_alerta,
        por_severidad=por_severidad,
        por_eps=por_eps,
    )


def convertir_a_lista(validaciones: list[Validacion]) -> list[RegistroValidacion]:
    return [_a_registro(v) for v in validaciones]


def calcular_total_paginas(total: int, page_size: int) -> int:
    return max(1, math.ceil(total / page_size)) if total else 1
