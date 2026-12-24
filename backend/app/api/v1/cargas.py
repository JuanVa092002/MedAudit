from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.acceso import obtener_bd, obtener_control, solo_admin, usuario_actual
from app.config import settings
from app.core import database
from app.models.carga import Carga
from app.models.control import Usuario
from app.schemas.carga import RespuestaErrorCarga, RespuestaListaCargas, RespuestaCarga
from app.services import cargas as servicio_cargas
from app.services import cuentas
from app.services.archivos import security_config
from app.services.etl import ARCHIVOS_REQUERIDOS
from app.services.lectura import preparar_archivo, verificar_cruce

router = APIRouter()


def _en_segundo_plano(base_datos: str | None, proceso, *args) -> None:
    db = database.fabrica_de(base_datos)()
    try:
        proceso(db, *args)
    finally:
        db.close()


def _respuesta_carga(c: Carga, **overrides) -> RespuestaCarga:
    data = {
        "carga_id": c.id,
        "estado": c.estado,
        "mensaje_usuario": c.mensaje_usuario,
        "progreso": c.progreso,
        "activa": c.activa,
        "ia_estado": getattr(c, "ia_estado", None) or "lista",
        "ia_mensaje": getattr(c, "ia_mensaje", None),
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }
    data.update(overrides)
    return RespuestaCarga(**data)


def _leer_subida(upload: UploadFile) -> bytes:
    # Se mira el tamaño antes de traer el archivo a memoria.
    if (upload.size or 0) > security_config.MAX_FILE_SIZE_BYTES:
        raise ValueError(f"{upload.filename}: El archivo supera el tamaño máximo permitido.")
    return upload.file.read()


def _rechazo(exc: ValueError) -> HTTPException:
    return HTTPException(
        status_code=400,
        detail={"error": True, "codigo": "ARCHIVO_INVALIDO", "mensaje": str(exc)},
    )


def _en_cola(carga: Carga) -> RespuestaCarga:
    return _respuesta_carga(
        carga,
        estado="procesando",
        mensaje_usuario="Uniendo historia clínica y prefactura…",
        progreso=0,
        activa=False,
        ia_estado="pendiente",
        ia_mensaje=None,
    )


# Las rutas de subida son síncronas: leer y validar no bloquea a otras clínicas.
@router.post("", response_model=RespuestaCarga, status_code=202)
def crear_carga(
    background_tasks: BackgroundTasks,
    pacientes: UploadFile = File(...),
    atenciones: UploadFile = File(...),
    historia_clinica: UploadFile = File(...),
    prefactura: UploadFile = File(...),
    cruce_validacion: UploadFile | None = File(None),
    db: Session = Depends(obtener_bd),
    usuario: Usuario = Depends(usuario_actual),
    control: Session = Depends(obtener_control),
) -> RespuestaCarga:
    ajustes = cuentas.ajustes_de(usuario.organizacion)
    subidas = {
        "pacientes": pacientes,
        "atenciones": atenciones,
        "historia_clinica": historia_clinica,
        "prefactura": prefactura,
    }
    try:
        # Se validan todos antes de guardar ninguno. El cruce manual no se usa.
        contenidos = {
            tipo: preparar_archivo(
                subida.filename,
                _leer_subida(subida),
                tipo,
                columnas=ARCHIVOS_REQUERIDOS[tipo],
                ajustes=ajustes,
            )
            for tipo, subida in subidas.items()
        }
        verificar_cruce(contenidos["historia_clinica"], contenidos["prefactura"])
    except ValueError as exc:
        raise _rechazo(exc) from exc

    carga_id = servicio_cargas.generar_id_carga()
    upload_dir = settings.uploads_dir / carga_id
    for tipo, contenido in contenidos.items():
        servicio_cargas.guardar_archivo_subido(upload_dir, f"{tipo}.csv", contenido)

    carga = servicio_cargas.crear_carga(db, carga_id)
    cuentas.registrar(control, "carga_subida", usuario=usuario, detalle=carga_id)
    background_tasks.add_task(
        _en_segundo_plano,
        usuario.organizacion.base_datos,
        servicio_cargas.procesar_etl_carga,
        carga_id,
        upload_dir,
        ajustes.get("equivalencias"),
    )
    return _en_cola(carga)


@router.post("/unificado", response_model=RespuestaCarga, status_code=202)
def crear_carga_unificada(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(obtener_bd),
    usuario: Usuario = Depends(usuario_actual),
    control: Session = Depends(obtener_control),
) -> RespuestaCarga:
    ajustes = cuentas.ajustes_de(usuario.organizacion)
    try:
        contenido = preparar_archivo(
            file.filename, _leer_subida(file), "unificado", ajustes=ajustes
        )
    except ValueError as exc:
        raise _rechazo(exc) from exc

    carga_id = servicio_cargas.generar_id_carga()
    ruta = servicio_cargas.guardar_archivo_subido(
        settings.uploads_dir / carga_id, "unificado.csv", contenido
    )
    carga = servicio_cargas.crear_carga(db, carga_id)
    cuentas.registrar(control, "carga_subida", usuario=usuario, detalle=carga_id)
    background_tasks.add_task(
        _en_segundo_plano,
        usuario.organizacion.base_datos,
        servicio_cargas.procesar_carga_unificada,
        carga_id,
        ruta,
        ajustes.get("equivalencias"),
    )
    return _en_cola(carga)


@router.get("", response_model=RespuestaListaCargas)
def listar_cargas(db: Session = Depends(obtener_bd)) -> RespuestaListaCargas:
    cargas = servicio_cargas.listar_cargas(db)
    items = [_respuesta_carga(c) for c in cargas]
    return RespuestaListaCargas(items=items, total=len(items))


@router.get("/{carga_id}", response_model=RespuestaCarga)
def obtener_carga(carga_id: str, db: Session = Depends(obtener_bd)) -> RespuestaCarga:
    carga = servicio_cargas.obtener_carga(db, carga_id)
    if not carga:
        raise HTTPException(status_code=404, detail="Carga no encontrada")
    return _respuesta_carga(carga)


@router.get("/{carga_id}/errores", response_model=RespuestaErrorCarga)
def obtener_errores_carga(carga_id: str, db: Session = Depends(obtener_bd)) -> RespuestaErrorCarga:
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


@router.delete("/{carga_id}", status_code=204)
def borrar_carga(
    carga_id: str,
    db: Session = Depends(obtener_bd),
    usuario: Usuario = Depends(solo_admin),
    control: Session = Depends(obtener_control),
) -> None:
    carga = servicio_cargas.obtener_carga(db, carga_id)
    if not carga:
        raise HTTPException(status_code=404, detail="Carga no encontrada")
    try:
        servicio_cargas.borrar_carga(db, carga)
    except servicio_cargas.CargaEnCurso as exc:
        raise HTTPException(status_code=409, detail="La carga aún se está procesando") from exc
    cuentas.registrar(control, "carga_borrada", usuario=usuario, detalle=carga_id)
