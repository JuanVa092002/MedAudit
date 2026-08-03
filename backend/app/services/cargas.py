from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.enriquecimiento import (
    aplicar_flags_deterministicos,
    enriquecer_pairwise_carga,
)
from app.services.etl import ejecutar_etl


def generar_id_carga() -> str:
    return f"carga-{uuid4().hex[:12]}"


def crear_carga(db: Session, carga_id: str) -> Carga:
    carga = Carga(
        id=carga_id,
        estado="recibida",
        progreso=0,
        mensaje_usuario="Carga recibida",
        ia_estado="pendiente",
        activa=False,
    )
    db.add(carga)
    db.commit()
    db.refresh(carga)
    return carga


def obtener_carga(db: Session, carga_id: str) -> Carga | None:
    return db.query(Carga).filter(Carga.id == carga_id).first()


def listar_cargas(db: Session) -> list[Carga]:
    return db.query(Carga).order_by(Carga.created_at.desc()).all()


def marcar_carga_activa(db: Session, carga_id: str) -> None:
    db.query(Carga).filter(Carga.activa.is_(True)).update({"activa": False})
    db.query(Carga).filter(Carga.id == carga_id).update({"activa": True})
    db.commit()


def _marcar_lista_y_enriquecer(db: Session, carga: Carga, total: int) -> None:
    """Marca ETL listo (UI puede leer estructurales + DIAG) y corre pairwise."""
    aplicar_flags_deterministicos(db, carga.id)
    marcar_carga_activa(db, carga.id)
    carga.estado = "lista"
    carga.progreso = 100
    carga.mensaje_usuario = f"Carga completada. {total} registros listos para auditoría."
    carga.detalle_tecnico = None
    carga.ia_estado = "pendiente"
    carga.ia_mensaje = "Enriquecimiento pairwise pendiente."
    db.commit()

    # Segundo plano del mismo worker: UI ya ve lista + DIAG; poll de ia_estado.
    enriquecer_pairwise_carga(db, carga.id)


def procesar_etl_carga(db: Session, carga_id: str, directorio_subida: Path) -> None:
    carga = obtener_carga(db, carga_id)
    if not carga:
        return

    try:
        carga.estado = "procesando"
        carga.progreso = 20
        carga.mensaje_usuario = "Uniendo historia clínica y prefactura…"
        carga.ia_estado = "pendiente"
        db.commit()

        registros = ejecutar_etl(directorio_subida)
        carga.progreso = 70
        carga.mensaje_usuario = "Guardando validaciones…"
        db.commit()

        db.query(Validacion).filter(Validacion.carga_id == carga_id).delete()
        for registro in registros:
            db.add(
                Validacion(
                    carga_id=carga_id,
                    **{k: v for k, v in registro.items() if k != "_fila_origen"},
                )
            )
        db.commit()

        carga.progreso = 90
        carga.mensaje_usuario = "Aplicando reglas determinísticas (DIAG / CUPS exacto)…"
        db.commit()

        _marcar_lista_y_enriquecer(db, carga, len(registros))
    except Exception as exc:
        carga.estado = "error"
        carga.progreso = 0
        carga.mensaje_usuario = "No se pudo procesar la carga. Revise los archivos e intente de nuevo."
        carga.detalle_tecnico = str(exc)
        carga.ia_estado = "error"
        carga.ia_mensaje = str(exc)
        db.commit()


def guardar_archivo_subido(directorio_subida: Path, nombre_archivo: str, contenido: bytes) -> Path:
    directorio_subida.mkdir(parents=True, exist_ok=True)
    ruta = directorio_subida / nombre_archivo
    ruta.write_bytes(contenido)
    return ruta


def procesar_carga_unificada(db: Session, carga_id: str, ruta_csv: Path) -> None:
    """Importa un CSV unificado como nueva carga activa."""
    from app.services.seed import cargar_validaciones_desde_csv

    carga = obtener_carga(db, carga_id)
    if not carga:
        return

    try:
        carga.estado = "procesando"
        carga.progreso = 20
        carga.mensaje_usuario = "Validando estructura del dataset unificado…"
        carga.ia_estado = "pendiente"
        db.commit()

        total = cargar_validaciones_desde_csv(db, ruta_csv, carga_id)

        carga.progreso = 80
        carga.mensaje_usuario = "Aplicando reglas determinísticas (DIAG / CUPS exacto)…"
        db.commit()

        _marcar_lista_y_enriquecer(db, carga, total)
    except Exception as exc:
        carga.estado = "error"
        carga.progreso = 0
        carga.mensaje_usuario = "No se pudo procesar el dataset unificado. Revise el archivo e intente de nuevo."
        carga.detalle_tecnico = str(exc)
        carga.ia_estado = "error"
        carga.ia_mensaje = str(exc)
        db.commit()
