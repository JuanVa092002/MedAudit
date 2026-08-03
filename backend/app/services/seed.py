"""Semilla inicial: carga el CSV unificado en la base de datos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.models.carga import Carga
from app.models.validacion import Validacion


def _bool_desde_csv(value) -> bool:
    if pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    return int(value) == 1


def _texto_seguro(value) -> str | None:
    if pd.isna(value) or value == "":
        return None
    return str(value)


def _validacion_desde_fila(fila, carga_id: str) -> Validacion:
    return Validacion(
        carga_id=carga_id,
        id_detalle=_texto_seguro(fila.get("id_detalle")),
        id_atencion=str(fila.get("id_atencion", "")),
        id_prefactura=_texto_seguro(fila.get("id_prefactura")),
        tipo_item=_texto_seguro(fila.get("tipo_item")),
        codigo_cups=_texto_seguro(fila.get("codigo_cups")),
        descripcion=_texto_seguro(fila.get("descripcion")),
        cantidad_realizada=int(fila.get("cantidad_realizada", 0) or 0),
        fecha_registro=_texto_seguro(fila.get("fecha_registro")),
        soporte_clinico=_texto_seguro(fila.get("soporte_clinico")),
        profesional_responsable=_texto_seguro(fila.get("profesional_responsable")),
        id_paciente_prefactura=_texto_seguro(fila.get("id_paciente_prefactura")),
        codigo_cups_facturado=_texto_seguro(fila.get("codigo_cups_facturado")),
        descripcion_servicio_facturado=_texto_seguro(fila.get("descripcion_servicio_facturado")),
        cantidad_facturada=int(fila.get("cantidad_facturada", 0) or 0),
        valor_unitario=float(fila.get("valor_unitario", 0) or 0),
        valor_total=float(fila.get("valor_total", 0) or 0),
        fecha_facturacion=_texto_seguro(fila.get("fecha_facturacion")),
        eps=_texto_seguro(fila.get("eps")),
        codigo_cups_unificado=_texto_seguro(fila.get("codigo_cups_unificado")),
        estado_conciliacion=str(fila.get("estado_conciliacion", "")),
        inconsistencia=str(fila.get("inconsistencia", "NO")),
        descripcion_inconsistencia=_texto_seguro(fila.get("descripcion_inconsistencia")),
        cantidad_discordante=_bool_desde_csv(fila.get("CANTIDAD_DISCORDANTE")),
        no_facturado=_bool_desde_csv(fila.get("NO_FACTURADO")),
        sin_soporte_clinico=_bool_desde_csv(fila.get("SIN_SOPORTE_CLINICO")),
        validado=_bool_desde_csv(fila.get("VALIDADO")),
        id_paciente_atencion=_texto_seguro(fila.get("id_paciente_atencion")),
        fecha_atencion_atencion=_texto_seguro(fila.get("fecha_atencion_atencion")),
        tipo_atencion_atencion=_texto_seguro(fila.get("tipo_atencion_atencion")),
        diagnostico_principal_cie10_atencion=_texto_seguro(fila.get("diagnostico_principal_cie10_atencion")),
        descripcion_diagnostico_atencion=_texto_seguro(fila.get("descripcion_diagnostico_atencion")),
        medico_tratante_atencion=_texto_seguro(fila.get("medico_tratante_atencion")),
        sede_atencion=_texto_seguro(fila.get("sede_atencion")),
        eps_atencion=_texto_seguro(fila.get("eps_atencion")),
        id_paciente_unificado=_texto_seguro(fila.get("id_paciente_unificado")),
        tipo_documento_paciente=_texto_seguro(fila.get("tipo_documento_paciente")),
        edad_paciente=int(fila["edad_paciente"]) if pd.notna(fila.get("edad_paciente")) else None,
        sexo_paciente=_texto_seguro(fila.get("sexo_paciente")),
        eps_paciente=_texto_seguro(fila.get("eps_paciente")),
        tipo_afiliacion_paciente=_texto_seguro(fila.get("tipo_afiliacion_paciente")),
        ciudad_paciente=_texto_seguro(fila.get("ciudad_paciente")),
    )


def cargar_validaciones_desde_csv(db: Session, ruta_csv: Path, carga_id: str) -> int:
    """Carga filas del CSV unificado en una carga existente."""
    if not ruta_csv.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta_csv}")

    df = pd.read_csv(ruta_csv, encoding="utf-8-sig")
    db.query(Validacion).filter(Validacion.carga_id == carga_id).delete()

    for _, fila in df.iterrows():
        db.add(_validacion_desde_fila(fila, carga_id))

    db.commit()
    return len(df)


def sembrar_desde_csv_unificado(db: Session, ruta_csv: Path, carga_id: str = "seed-inicial") -> int:
    if not ruta_csv.exists():
        return 0

    carga = Carga(
        id=carga_id,
        estado="lista",
        progreso=100,
        mensaje_usuario="Dataset inicial cargado desde CSV unificado",
        ia_estado="pendiente",
        activa=True,
    )
    db.add(carga)
    db.commit()
    total = cargar_validaciones_desde_csv(db, ruta_csv, carga_id)

    from app.services.enriquecimiento import aplicar_flags_deterministicos

    # Solo flags determinísticos en seed (evita cargar el modelo pairwise al arrancar).
    aplicar_flags_deterministicos(db, carga_id)
    carga = db.query(Carga).filter(Carga.id == carga_id).first()
    if carga:
        carga.ia_estado = "lista"
        carga.ia_mensaje = "Seed: flags determinísticos aplicados (pairwise omitido)."
    db.commit()
    return total

