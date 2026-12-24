from __future__ import annotations

import logging
import shutil
from pathlib import Path
from threading import Lock
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import settings
from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.enriquecimiento import (
    aplicar_flags_deterministicos,
    enriquecer_pairwise_carga,
)
from app.services.etl import ejecutar_etl
from app.services.seed import cargar_validaciones_desde_csv, guardar_registros


registro = logging.getLogger("medaudit.cargas")

# Un trabajo pesado a la vez: el modelo y la memoria se comparten entre clínicas.
_turno_cruce = Lock()
_turno_modelo = Lock()

_EN_CURSO = ("recibida", "procesando")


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


def enriquecer(db: Session, carga_id: str, equivalencias: dict | None = None) -> None:
    with _turno_modelo:
        enriquecer_pairwise_carga(db, carga_id, equivalencias)


def borrar_archivos_subidos(carga_id: str) -> None:
    """Los archivos originales traen datos de pacientes: no se conservan."""
    shutil.rmtree(settings.uploads_dir / carga_id, ignore_errors=True)


def _marcar_lista_y_enriquecer(
    db: Session, carga: Carga, total: int, equivalencias: dict | None = None
) -> None:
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
    enriquecer(db, carga.id, equivalencias)


def _marcar_error(db: Session, carga_id: str, mensaje: str, exc: Exception) -> None:
    registro.exception("Falló la carga %s", carga_id)
    db.rollback()
    carga = obtener_carga(db, carga_id)
    if not carga:
        return
    carga.estado = "error"
    carga.progreso = 0
    carga.mensaje_usuario = mensaje
    carga.detalle_tecnico = str(exc)[:2000]
    carga.ia_estado = "error"
    carga.ia_mensaje = str(exc)[:500]
    db.commit()


def procesar_etl_carga(
    db: Session, carga_id: str, directorio_subida: Path, equivalencias: dict | None = None
) -> None:
    carga = obtener_carga(db, carga_id)
    if not carga:
        return

    try:
        carga.estado = "procesando"
        carga.progreso = 20
        carga.mensaje_usuario = "Uniendo historia clínica y prefactura…"
        carga.ia_estado = "pendiente"
        db.commit()

        with _turno_cruce:
            registros = ejecutar_etl(directorio_subida)
            carga.progreso = 70
            carga.mensaje_usuario = "Guardando validaciones…"
            db.commit()

            guardar_registros(db, carga_id, registros)

        carga.progreso = 90
        carga.mensaje_usuario = "Aplicando reglas determinísticas (DIAG / CUPS exacto)…"
        db.commit()

        total = len(registros)
        del registros
        _marcar_lista_y_enriquecer(db, carga, total, equivalencias)
    except Exception as exc:
        _marcar_error(
            db, carga_id,
            "No se pudo procesar la carga. Revise los archivos e intente de nuevo.", exc,
        )
    finally:
        borrar_archivos_subidos(carga_id)


def guardar_archivo_subido(directorio_subida: Path, nombre_archivo: str, contenido: bytes) -> Path:
    directorio_subida.mkdir(parents=True, exist_ok=True)
    ruta = directorio_subida / nombre_archivo
    ruta.write_bytes(contenido)
    return ruta


def procesar_carga_unificada(
    db: Session, carga_id: str, ruta_csv: Path, equivalencias: dict | None = None
) -> None:
    """Importa un CSV unificado como nueva carga activa."""
    carga = obtener_carga(db, carga_id)
    if not carga:
        return

    try:
        carga.estado = "procesando"
        carga.progreso = 20
        carga.mensaje_usuario = "Validando estructura del dataset unificado…"
        carga.ia_estado = "pendiente"
        db.commit()

        with _turno_cruce:
            total = cargar_validaciones_desde_csv(db, ruta_csv, carga_id)

        carga.progreso = 80
        carga.mensaje_usuario = "Aplicando reglas determinísticas (DIAG / CUPS exacto)…"
        db.commit()

        _marcar_lista_y_enriquecer(db, carga, total, equivalencias)
    except Exception as exc:
        _marcar_error(
            db, carga_id,
            "No se pudo procesar el dataset unificado. Revise el archivo e intente de nuevo.", exc,
        )
    finally:
        borrar_archivos_subidos(carga_id)


class CargaEnCurso(RuntimeError):
    pass


def borrar_carga(db: Session, carga: Carga) -> None:
    """Elimina una auditoría y sus registros. La activa pasa a la más reciente."""
    if carga.estado in _EN_CURSO or carga.ia_estado == "procesando":
        raise CargaEnCurso
    carga_id, era_activa = carga.id, carga.activa
    db.query(Validacion).filter(Validacion.carga_id == carga_id).delete()
    db.query(Carga).filter(Carga.id == carga_id).delete()
    db.commit()
    borrar_archivos_subidos(carga_id)
    if era_activa:
        anterior = (
            db.query(Carga)
            .filter(Carga.estado == "lista")
            .order_by(Carga.created_at.desc())
            .first()
        )
        if anterior:
            marcar_carga_activa(db, anterior.id)


def recuperar_interrumpidas(db: Session) -> list[str]:
    """Tras un reinicio: cierra las cargas a medias y devuelve las que faltan por modelo."""
    for carga in db.query(Carga).filter(Carga.estado.in_(_EN_CURSO)).all():
        carga.estado = "error"
        carga.progreso = 0
        carga.mensaje_usuario = "El proceso se interrumpió. Vuelve a subir los archivos."
        carga.ia_estado = "error"
        borrar_archivos_subidos(carga.id)
    db.commit()
    pendientes = db.query(Carga.id).filter(
        Carga.estado == "lista", Carga.ia_estado.in_(("pendiente", "procesando"))
    )
    return [fila.id for fila in pendientes]
