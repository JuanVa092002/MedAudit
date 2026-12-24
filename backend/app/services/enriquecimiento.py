"""Persistencia de flags determinísticos + enriquecimiento pairwise en segundo plano.

DIAGNOSTICO_NO_RELACIONADO y CODIGO exacto se calculan al terminar el ETL (baratos).
El cross-encoder pairwise (resto de CODIGO_NO_COINCIDE) corre después de marcar la
carga como ``lista``, actualizando ``ia_estado`` para que el frontend pueda hacer poll.
"""

from __future__ import annotations

from sqlalchemy import Row, select, update
from sqlalchemy.orm import Session

from app.ml.service import (
    calcular_estado_deterministico,
    materializar_estado_en_registro,
    servicio_modelos,
)
from app.models.carga import Carga
from app.models.validacion import Validacion


def _validacion_a_dict(v: Row) -> dict:
    return {
        "codigo_cups": v.codigo_cups,
        "codigo_cups_facturado": v.codigo_cups_facturado,
        "descripcion": v.descripcion,
        "descripcion_servicio_facturado": v.descripcion_servicio_facturado,
        "descripcion_diagnostico_atencion": v.descripcion_diagnostico_atencion,
        "diagnostico_principal_cie10_atencion": v.diagnostico_principal_cie10_atencion,
        "cantidad_discordante": v.cantidad_discordante,
        "no_facturado": v.no_facturado,
        "sin_soporte_clinico": v.sin_soporte_clinico,
        "cantidad_realizada": v.cantidad_realizada,
        "cantidad_facturada": v.cantidad_facturada,
        "sexo_paciente": v.sexo_paciente,
    }


_LOTE = 5000
_COLUMNAS = tuple(
    getattr(Validacion, nombre)
    for nombre in (
        "id", "codigo_cups", "codigo_cups_facturado", "descripcion",
        "descripcion_servicio_facturado", "descripcion_diagnostico_atencion",
        "diagnostico_principal_cie10_atencion", "cantidad_discordante", "no_facturado",
        "sin_soporte_clinico", "cantidad_realizada", "cantidad_facturada", "sexo_paciente",
        "codigo_no_coincide",
    )
)


def _leer_filas(db: Session, carga_id: str) -> list[Row]:
    consulta = select(*_COLUMNAS).where(Validacion.carga_id == carga_id).order_by(Validacion.id)
    return list(db.execute(consulta))


def _cambios(fila_id: int, estado: dict) -> dict:
    payload: dict = {}
    materializar_estado_en_registro(payload, estado)
    return {
        "id": fila_id,
        "diagnostico_no_relacionado": bool(payload["DIAGNOSTICO_NO_RELACIONADO"]),
        "codigo_no_coincide": bool(payload["CODIGO_NO_COINCIDE"]),
        "incompatible_sexo": bool(payload["INCOMPATIBLE_SEXO"]),
        "advertencia_codigo": payload["advertencia_codigo"],
        "justificacion": payload["justificacion"],
        "accion_recomendada": payload["accion_recomendada"],
        "validado": bool(payload["VALIDADO"]),
    }


def _guardar(db: Session, cambios: list[dict]) -> None:
    for inicio in range(0, len(cambios), _LOTE):
        db.execute(update(Validacion), cambios[inicio : inicio + _LOTE])


def aplicar_flags_deterministicos(db: Session, carga_id: str) -> int:
    """Persiste DIAG + CODIGO exacto. Devuelve cuántas filas quedan para pairwise."""
    pendientes = 0
    cambios: list[dict] = []
    for v in _leer_filas(db, carga_id):
        estado = calcular_estado_deterministico(_validacion_a_dict(v))
        cambios.append(_cambios(v.id, estado))
        if estado["pendiente_pairwise"]:
            pendientes += 1
    _guardar(db, cambios)
    return pendientes


def enriquecer_pairwise_carga(
    db: Session, carga_id: str, equivalencias: dict | None = None
) -> None:
    """Corre pairwise sobre candidatos y marca ``ia_estado`` en la carga."""
    carga = db.query(Carga).filter(Carga.id == carga_id).first()
    if not carga:
        return

    carga.ia_estado = "procesando"
    carga.ia_mensaje = "Comparando texto clínico con CUPS facturado (pairwise)…"
    db.commit()

    try:
        filas = _leer_filas(db, carga_id)
        estados: list[dict] = []
        pendientes: list[tuple[int, str, str]] = []

        for idx, v in enumerate(filas):
            estado = calcular_estado_deterministico(_validacion_a_dict(v))
            # Respetar CODIGO ya marcado por desigualdad exacta (no re-evaluar).
            if v.codigo_no_coincide and not estado["pendiente_pairwise"]:
                estado["cod_no_co"] = True
            if estado["pendiente_pairwise"]:
                pendientes.append(
                    (idx, estado["texto_catalogo"], estado["cups_facturado"])
                )
            estados.append(estado)

        evaluados = servicio_modelos.aplicar_pairwise_a_estados(
            estados, pendientes, equivalencias
        )

        _guardar(db, [_cambios(v.id, estado) for v, estado in zip(filas, estados)])

        carga.ia_estado = "lista"
        carga.ia_mensaje = (
            f"Revisión CUPS lista: {evaluados} combinaciones distintas evaluadas con el modelo."
            if evaluados
            else "Sin combinaciones para el modelo; CODIGO solo por regla exacta."
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        carga = db.query(Carga).filter(Carga.id == carga_id).first()
        if carga:
            carga.ia_estado = "error"
            carga.ia_mensaje = f"Error en enriquecimiento pairwise: {exc}"
            db.commit()
        # No re-lanzar: la carga estructural ya está ``lista`` y usable.
