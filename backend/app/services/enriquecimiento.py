"""Persistencia de flags determinísticos + enriquecimiento pairwise en segundo plano.

DIAGNOSTICO_NO_RELACIONADO y CODIGO exacto se calculan al terminar el ETL (baratos).
El cross-encoder pairwise (resto de CODIGO_NO_COINCIDE) corre después de marcar la
carga como ``lista``, actualizando ``ia_estado`` para que el frontend pueda hacer poll.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.ml.service import (
    calcular_estado_deterministico,
    materializar_estado_en_registro,
    servicio_modelos,
)
from app.models.carga import Carga
from app.models.validacion import Validacion


def _validacion_a_dict(v: Validacion) -> dict:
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
    }


def _aplicar_estado_a_orm(v: Validacion, estado: dict) -> None:
    payload: dict = {}
    materializar_estado_en_registro(payload, estado)
    v.diagnostico_no_relacionado = bool(payload["DIAGNOSTICO_NO_RELACIONADO"])
    v.codigo_no_coincide = bool(payload["CODIGO_NO_COINCIDE"])
    v.justificacion = payload["justificacion"]
    v.accion_recomendada = payload["accion_recomendada"]
    v.validado = bool(payload["VALIDADO"])


def aplicar_flags_deterministicos(db: Session, carga_id: str) -> int:
    """Persiste DIAG + CODIGO exacto. Devuelve cuántas filas quedan para pairwise."""
    filas = db.query(Validacion).filter(Validacion.carga_id == carga_id).all()
    pendientes = 0
    for v in filas:
        estado = calcular_estado_deterministico(_validacion_a_dict(v))
        _aplicar_estado_a_orm(v, estado)
        if estado["pendiente_pairwise"]:
            pendientes += 1
    return pendientes


def enriquecer_pairwise_carga(db: Session, carga_id: str) -> None:
    """Corre pairwise sobre candidatos y marca ``ia_estado`` en la carga."""
    carga = db.query(Carga).filter(Carga.id == carga_id).first()
    if not carga:
        return

    carga.ia_estado = "procesando"
    carga.ia_mensaje = "Comparando texto clínico con CUPS facturado (pairwise)…"
    db.commit()

    try:
        filas = db.query(Validacion).filter(Validacion.carga_id == carga_id).all()
        estados: list[dict] = []
        pendientes: list[tuple[int, str, str]] = []

        for idx, v in enumerate(filas):
            estado = calcular_estado_deterministico(_validacion_a_dict(v))
            # Respetar CODIGO ya marcado por desigualdad exacta (no re-evaluar).
            if v.codigo_no_coincide and not estado["pendiente_pairwise"]:
                estado["cod_no_co"] = True
            if estado["pendiente_pairwise"]:
                pendientes.append(
                    (idx, estado["texto_clinico"], v.codigo_cups_facturado or "")
                )
            estados.append(estado)

        servicio_modelos.aplicar_pairwise_a_estados(estados, pendientes)

        for v, estado in zip(filas, estados):
            _aplicar_estado_a_orm(v, estado)

        carga.ia_estado = "lista"
        carga.ia_mensaje = (
            f"Enriquecimiento CUPS listo ({len(pendientes)} filas evaluadas con pairwise)."
            if pendientes
            else "Sin candidatos pairwise; CODIGO solo por regla exacta."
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
