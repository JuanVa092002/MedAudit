from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.core import database
from app.core.database import obtener_sesion_bd
from app.schemas.carga import RespuestaErrorCarga, RespuestaListaCargas, RespuestaCarga
from app.services import cargas as servicio_cargas

router = APIRouter()

MAPEO_ARCHIVOS = {
    "pacientes": "pacientes.csv",
    "atenciones": "atenciones.csv",
    "historia_clinica": "historia_clinica.csv",
    "prefactura": "prefactura.csv",
    "cruce_validacion": "cruce_validacion.csv",
}


def _ejecutar_etl_en_segundo_plano(carga_id: str, upload_dir: Path) -> None:
    db = database.SesionLocal()
    try:
        servicio_cargas.procesar_etl_carga(db, carga_id, upload_dir)
    finally:
        db.close()


def _ejecutar_unificado_en_segundo_plano(carga_id: str, ruta_csv: Path) -> None:
    db = database.SesionLocal()
    try:
        servicio_cargas.procesar_carga_unificada(db, carga_id, ruta_csv)
    finally:
        db.close()


@router.post("", response_model=RespuestaCarga, status_code=202)
async def crear_carga(
    background_tasks: BackgroundTasks,
    pacientes: UploadFile = File(...),
    atenciones: UploadFile = File(...),
    historia_clinica: UploadFile = File(...),
    prefactura: UploadFile = File(...),
    cruce_validacion: UploadFile | None = File(None),
    db: Session = Depends(obtener_sesion_bd),
) -> RespuestaCarga:
    carga_id = servicio_cargas.generar_id_carga()
    upload_dir = settings.uploads_dir / carga_id

    try:
        files = {
            "pacientes": pacientes,
            "atenciones": atenciones,
            "historia_clinica": historia_clinica,
            "prefactura": prefactura,
        }
        if cruce_validacion:
            files["cruce_validacion"] = cruce_validacion

        for key, upload in files.items():
            content = await upload.read()
            if not content:
                raise ValueError(f"El archivo {MAPEO_ARCHIVOS[key]} está vacío")
            servicio_cargas.guardar_archivo_subido(upload_dir, MAPEO_ARCHIVOS[key], content)

        carga = servicio_cargas.crear_carga(db, carga_id)
        background_tasks.add_task(_ejecutar_etl_en_segundo_plano, carga_id, upload_dir)

        return RespuestaCarga(
            carga_id=carga.id,
            estado="procesando",
            mensaje_usuario="Uniendo historia clínica y prefactura…",
            progreso=0,
            activa=False,
            created_at=carga.created_at,
            updated_at=carga.updated_at,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": True,
                "codigo": "ARCHIVO_INVALIDO",
                "mensaje": str(exc),
            },
        ) from exc


@router.post("/unificado", response_model=RespuestaCarga, status_code=202)
async def crear_carga_unificada(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(obtener_sesion_bd),
) -> RespuestaCarga:
    carga_id = servicio_cargas.generar_id_carga()
    upload_dir = settings.uploads_dir / carga_id

    try:
        content = await file.read()
        if not content:
            raise ValueError("El archivo CSV está vacío")

        ruta_csv = servicio_cargas.guardar_archivo_subido(
            upload_dir, "datos_unificados.csv", content
        )
        carga = servicio_cargas.crear_carga(db, carga_id)
        background_tasks.add_task(_ejecutar_unificado_en_segundo_plano, carga_id, ruta_csv)

        return RespuestaCarga(
            carga_id=carga.id,
            estado="procesando",
            mensaje_usuario="Importando dataset unificado…",
            progreso=0,
            activa=False,
            created_at=carga.created_at,
            updated_at=carga.updated_at,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "error": True,
                "codigo": "ARCHIVO_INVALIDO",
                "mensaje": str(exc),
            },
        ) from exc


@router.get("", response_model=RespuestaListaCargas)
def listar_cargas(db: Session = Depends(obtener_sesion_bd)) -> RespuestaListaCargas:
    cargas = servicio_cargas.listar_cargas(db)
    items = [
        RespuestaCarga(
            carga_id=c.id,
            estado=c.estado,  # type: ignore[arg-type]
            mensaje_usuario=c.mensaje_usuario,
            progreso=c.progreso,
            activa=c.activa,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in cargas
    ]
    return RespuestaListaCargas(items=items, total=len(items))


@router.get("/{carga_id}", response_model=RespuestaCarga)
def obtener_carga(carga_id: str, db: Session = Depends(obtener_sesion_bd)) -> RespuestaCarga:
    carga = servicio_cargas.obtener_carga(db, carga_id)
    if not carga:
        raise HTTPException(status_code=404, detail="Carga no encontrada")
    return RespuestaCarga(
        carga_id=carga.id,
        estado=carga.estado,  # type: ignore[arg-type]
        mensaje_usuario=carga.mensaje_usuario,
        progreso=carga.progreso,
        activa=carga.activa,
        created_at=carga.created_at,
        updated_at=carga.updated_at,
    )


@router.get("/{carga_id}/errores", response_model=RespuestaErrorCarga)
def obtener_errores_carga(carga_id: str, db: Session = Depends(obtener_sesion_bd)) -> RespuestaErrorCarga:
    carga = servicio_cargas.obtener_carga(db, carga_id)
    if not carga:
        raise HTTPException(status_code=404, detail="Carga no encontrada")
    if carga.estado != "error":
        raise HTTPException(status_code=404, detail="La carga no tiene errores")
    return RespuestaErrorCarga(
        carga_id=carga.id,
        mensaje_usuario=carga.mensaje_usuario,
        detalle_tecnico=carga.detalle_tecnico,
    )
