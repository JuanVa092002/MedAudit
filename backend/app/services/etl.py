"""ETL: transforma CSV crudos subidos por la IPS al formato de datos_unificados_validaciones.csv."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.services.rules import calcular_banderas

ARCHIVOS_REQUERIDOS = {
    "pacientes": ["id_paciente", "tipo_documento", "edad", "sexo", "eps", "tipo_afiliacion", "ciudad"],
    "atenciones": [
        "id_atencion",
        "id_paciente",
        "fecha_atencion",
        "tipo_atencion",
        "diagnostico_principal_cie10",
        "descripcion_diagnostico",
        "medico_tratante",
        "sede",
        "eps",
    ],
    "historia_clinica": [
        "id_detalle",
        "id_atencion",
        "tipo_item",
        "codigo_cups",
        "descripcion",
        "cantidad_realizada",
        "fecha_registro",
        "soporte_clinico",
        "profesional_responsable",
    ],
    "prefactura": [
        "id_prefactura",
        "id_atencion",
        "id_paciente",
        "codigo_cups_facturado",
        "descripcion_servicio_facturado",
        "cantidad_facturada",
        "valor_unitario",
        "valor_total",
        "fecha_facturacion",
        "eps",
    ],
}


def validar_columnas_csv(df: pd.DataFrame, requeridas: list[str], etiqueta: str) -> None:
    faltantes = [col for col in requeridas if col not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en {etiqueta}: {', '.join(faltantes)}")


def _entero_seguro(value, default: int = 0) -> int:
    if pd.isna(value):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _float_seguro(value, default: float = 0.0) -> float:
    if pd.isna(value):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _texto_seguro(value) -> str | None:
    if pd.isna(value) or value == "":
        return None
    return str(value)


def ejecutar_etl(directorio_subida: Path) -> list[dict]:
    pacientes = pd.read_csv(directorio_subida / "pacientes.csv")
    atenciones = pd.read_csv(directorio_subida / "atenciones.csv")
    hc = pd.read_csv(directorio_subida / "historia_clinica.csv")
    pref = pd.read_csv(directorio_subida / "prefactura.csv")

    validar_columnas_csv(pacientes, ARCHIVOS_REQUERIDOS["pacientes"], "pacientes.csv")
    validar_columnas_csv(atenciones, ARCHIVOS_REQUERIDOS["atenciones"], "atenciones.csv")
    validar_columnas_csv(hc, ARCHIVOS_REQUERIDOS["historia_clinica"], "historia_clinica.csv")
    validar_columnas_csv(pref, ARCHIVOS_REQUERIDOS["prefactura"], "prefactura.csv")

    hc = hc.copy()
    pref = pref.copy()
    hc["codigo_cups"] = hc["codigo_cups"].astype(str)
    pref["codigo_cups_facturado"] = pref["codigo_cups_facturado"].astype(str)

    unificado = pd.merge(
        hc,
        pref,
        left_on=["id_atencion", "codigo_cups"],
        right_on=["id_atencion", "codigo_cups_facturado"],
        how="outer",
        suffixes=("_hc", "_pf"),
    )

    unificado = unificado.merge(atenciones, on="id_atencion", how="left", suffixes=("", "_at"))
    unificado = unificado.merge(
        pacientes,
        left_on="id_paciente",
        right_on="id_paciente",
        how="left",
        suffixes=("", "_pac"),
    )

    registros: list[dict] = []
    for idx, fila in unificado.iterrows():
        tiene_hc = pd.notna(fila.get("id_detalle"))
        tiene_pf = pd.notna(fila.get("id_prefactura"))

        if tiene_hc and tiene_pf:
            estado = "COINCIDE"
            codigo_unificado = _texto_seguro(fila.get("codigo_cups"))
        elif tiene_hc:
            estado = "SOLO_HISTORIA_CLINICA"
            codigo_unificado = _texto_seguro(fila.get("codigo_cups"))
        else:
            estado = "SOLO_PREFACTURA"
            codigo_unificado = _texto_seguro(fila.get("codigo_cups_facturado"))

        cantidad_realizada = _entero_seguro(fila.get("cantidad_realizada"))
        cantidad_facturada = _entero_seguro(fila.get("cantidad_facturada"))
        soporte = _texto_seguro(fila.get("soporte_clinico"))

        banderas = calcular_banderas(
            estado_conciliacion=estado,
            cantidad_realizada=cantidad_realizada,
            cantidad_facturada=cantidad_facturada,
            soporte_clinico=soporte,
        )

        id_paciente_atencion = _texto_seguro(fila.get("id_paciente"))
        id_paciente_unificado = id_paciente_atencion or _texto_seguro(fila.get("id_paciente_pf"))

        registros.append(
            {
                "id_detalle": _texto_seguro(fila.get("id_detalle")),
                "id_atencion": _texto_seguro(fila.get("id_atencion")) or "",
                "id_prefactura": _texto_seguro(fila.get("id_prefactura")),
                "tipo_item": _texto_seguro(fila.get("tipo_item")),
                "codigo_cups": _texto_seguro(fila.get("codigo_cups")),
                "descripcion": _texto_seguro(fila.get("descripcion")),
                "cantidad_realizada": cantidad_realizada,
                "fecha_registro": _texto_seguro(fila.get("fecha_registro")),
                "soporte_clinico": soporte,
                "profesional_responsable": _texto_seguro(fila.get("profesional_responsable")),
                "id_paciente_prefactura": _texto_seguro(fila.get("id_paciente_prefactura"))
                or _texto_seguro(fila.get("id_paciente")),
                "codigo_cups_facturado": _texto_seguro(fila.get("codigo_cups_facturado")),
                "descripcion_servicio_facturado": _texto_seguro(fila.get("descripcion_servicio_facturado")),
                "cantidad_facturada": cantidad_facturada,
                "valor_unitario": _float_seguro(fila.get("valor_unitario")),
                "valor_total": _float_seguro(fila.get("valor_total")),
                "fecha_facturacion": _texto_seguro(fila.get("fecha_facturacion")),
                "eps": _texto_seguro(fila.get("eps_pf")) or _texto_seguro(fila.get("eps")),
                "codigo_cups_unificado": codigo_unificado,
                "estado_conciliacion": estado,
                "inconsistencia": banderas["inconsistencia"],
                "descripcion_inconsistencia": banderas["descripcion_inconsistencia"],
                "cantidad_discordante": banderas["cantidad_discordante"],
                "no_facturado": banderas["no_facturado"],
                "sin_soporte_clinico": banderas["sin_soporte_clinico"],
                "validado": banderas["validado"],
                "id_paciente_atencion": id_paciente_atencion,
                "fecha_atencion_atencion": _texto_seguro(fila.get("fecha_atencion")),
                "tipo_atencion_atencion": _texto_seguro(fila.get("tipo_atencion")),
                "diagnostico_principal_cie10_atencion": _texto_seguro(fila.get("diagnostico_principal_cie10")),
                "descripcion_diagnostico_atencion": _texto_seguro(fila.get("descripcion_diagnostico")),
                "medico_tratante_atencion": _texto_seguro(fila.get("medico_tratante")),
                "sede_atencion": _texto_seguro(fila.get("sede")),
                "eps_atencion": _texto_seguro(fila.get("eps_at")) or _texto_seguro(fila.get("eps")),
                "id_paciente_unificado": id_paciente_unificado,
                "tipo_documento_paciente": _texto_seguro(fila.get("tipo_documento")),
                "edad_paciente": _entero_seguro(fila.get("edad"), default=0)
                if pd.notna(fila.get("edad"))
                else None,
                "sexo_paciente": _texto_seguro(fila.get("sexo")),
                "eps_paciente": _texto_seguro(fila.get("eps_pac")) or _texto_seguro(fila.get("eps")),
                "tipo_afiliacion_paciente": _texto_seguro(fila.get("tipo_afiliacion")),
                "ciudad_paciente": _texto_seguro(fila.get("ciudad")),
                "_fila_origen": idx + 1,
            }
        )

    return registros
