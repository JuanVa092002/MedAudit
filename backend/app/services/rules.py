"""Reglas de negocio: banderas de inconsistencia y alertas para inferencia dummy."""


def calcular_banderas(
    *,
    estado_conciliacion: str,
    cantidad_realizada: int,
    cantidad_facturada: int,
    soporte_clinico: str | None,
) -> dict:
    cantidad_discordante = (
        estado_conciliacion == "COINCIDE"
        and cantidad_realizada != cantidad_facturada
    )
    no_facturado = estado_conciliacion == "SOLO_HISTORIA_CLINICA"
    sin_soporte_clinico = estado_conciliacion == "SOLO_PREFACTURA" or (
        estado_conciliacion == "COINCIDE"
        and (soporte_clinico or "").upper() != "SI"
    )
    validado = not (cantidad_discordante or no_facturado or sin_soporte_clinico)

    inconsistencia = "SI" if estado_conciliacion in {
        "SOLO_HISTORIA_CLINICA",
        "SOLO_PREFACTURA",
    } else "NO"

    descripcion = None
    if estado_conciliacion == "SOLO_HISTORIA_CLINICA":
        descripcion = "Detalle clínico sin prefactura relacionada"
    elif estado_conciliacion == "SOLO_PREFACTURA":
        descripcion = "Prefactura sin detalle de historia clínica relacionado"

    return {
        "cantidad_discordante": cantidad_discordante,
        "no_facturado": no_facturado,
        "sin_soporte_clinico": sin_soporte_clinico,
        "validado": validado,
        "inconsistencia": inconsistencia,
        "descripcion_inconsistencia": descripcion,
    }


def construir_alertas_desde_registro(registro: dict, modelo_usado: str) -> list[dict]:
    alertas: list[dict] = []
    codigo = registro.get("codigo_cups_unificado") or registro.get("codigo_cups")

    if registro.get("cantidad_discordante") or (
        registro.get("estado_conciliacion") == "COINCIDE"
        and registro.get("cantidad_realizada", 0) != registro.get("cantidad_facturada", 0)
    ):
        cr = registro.get("cantidad_realizada", 0)
        cf = registro.get("cantidad_facturada", 0)
        alertas.append(
            {
                "tipo": "CANTIDAD_DISCORDANTE",
                "severidad": "MEDIA",
                "titulo": "Cantidad incorrecta",
                "mensaje": f"Se facturaron {cf} y en HC hay {cr}",
                "probabilidad": 0.91,
                "modelo_usado": modelo_usado,
                "codigo_cups": codigo,
            }
        )

    if registro.get("no_facturado") or registro.get("estado_conciliacion") == "SOLO_HISTORIA_CLINICA":
        alertas.append(
            {
                "tipo": "NO_FACTURADO",
                "severidad": "ALTA",
                "titulo": "Procedimiento no facturado",
                "mensaje": "Existe registro en historia clínica sin prefactura relacionada",
                "probabilidad": 0.95,
                "modelo_usado": modelo_usado,
                "codigo_cups": codigo,
            }
        )

    if registro.get("sin_soporte_clinico") or registro.get("estado_conciliacion") == "SOLO_PREFACTURA":
        alertas.append(
            {
                "tipo": "SIN_SOPORTE_CLINICO",
                "severidad": "ALTA",
                "titulo": "Sin soporte clínico",
                "mensaje": "Prefactura sin detalle de historia clínica relacionado",
                "probabilidad": 0.93,
                "modelo_usado": modelo_usado,
                "codigo_cups": codigo,
            }
        )

    return alertas


def validacion_a_dict(validacion) -> dict:
    return {
        "id": validacion.id,
        "id_detalle": validacion.id_detalle,
        "id_atencion": validacion.id_atencion,
        "estado_conciliacion": validacion.estado_conciliacion,
        "codigo_cups": validacion.codigo_cups,
        "codigo_cups_unificado": validacion.codigo_cups_unificado,
        "cantidad_realizada": validacion.cantidad_realizada,
        "cantidad_facturada": validacion.cantidad_facturada,
        "soporte_clinico": validacion.soporte_clinico,
        "cantidad_discordante": validacion.cantidad_discordante,
        "no_facturado": validacion.no_facturado,
        "sin_soporte_clinico": validacion.sin_soporte_clinico,
        "descripcion": validacion.descripcion,
        "descripcion_diagnostico_atencion": validacion.descripcion_diagnostico_atencion,
        "descripcion_servicio_facturado": validacion.descripcion_servicio_facturado,
    }
