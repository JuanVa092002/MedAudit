"""Semilla inicial: carga el CSV unificado en la base de datos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.conciliacion import construir_registros, lineas_desde_unificado

COLUMNAS_UNIFICADO = (
    "id_atencion",
    "id_detalle",
    "id_prefactura",
    "codigo_cups",
    "codigo_cups_facturado",
    "cantidad_realizada",
    "cantidad_facturada",
)


def cargar_validaciones_desde_csv(db: Session, ruta_csv: Path, carga_id: str) -> int:
    """Carga un CSV unificado: recalcula el cruce y las banderas."""
    if not ruta_csv.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta_csv}")

    df = pd.read_csv(ruta_csv, encoding="utf-8-sig", dtype=str)
    faltantes = [c for c in COLUMNAS_UNIFICADO if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en el CSV unificado: {', '.join(faltantes)}")

    registros = construir_registros(*lineas_desde_unificado(df))
    guardar_registros(db, carga_id, registros)
    return len(registros)


def guardar_registros(db: Session, carga_id: str, registros: list[dict]) -> None:
    db.query(Validacion).filter(Validacion.carga_id == carga_id).delete()
    # Inserción por lotes: con decenas de miles de líneas, los objetos ORM pesan demasiado.
    for inicio in range(0, len(registros), 5000):
        db.execute(
            insert(Validacion),
            [
                {"carga_id": carga_id, **{k: v for k, v in r.items() if k != "_fila_origen"}}
                for r in registros[inicio : inicio + 5000]
            ],
        )
    db.commit()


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

    # La semilla pasa por el mismo enriquecimiento que una carga nueva.
    from app.services.enriquecimiento import (
        aplicar_flags_deterministicos,
        enriquecer_pairwise_carga,
    )

    aplicar_flags_deterministicos(db, carga_id)
    db.commit()
    enriquecer_pairwise_carga(db, carga_id)
    return total


def resembrar_demo(db: Session, ruta_csv: Path, carga_id: str = "seed-inicial") -> int:
    """Vuelve a crear solo la carga de demostración; las demás no se tocan."""
    activa = db.query(Carga).filter(Carga.activa.is_(True)).first()
    previa = activa.id if activa else None
    db.query(Validacion).filter(Validacion.carga_id == carga_id).delete()
    db.query(Carga).filter(Carga.id == carga_id).delete()
    db.commit()
    total = sembrar_desde_csv_unificado(db, ruta_csv, carga_id)
    if previa and previa != carga_id:
        db.query(Carga).update({"activa": False})
        db.query(Carga).filter(Carga.id == previa).update({"activa": True})
        db.commit()
    return total
