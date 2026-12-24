import logging
from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

from app.api.v1.router import api_router
from app.config import settings
from app.core import database
from app.models.control import Organizacion
from app.models.validacion import Validacion
from app.schemas.health import RespuestaSalud
from app.services import cargas, cuentas
from app.services.seed import sembrar_desde_csv_unificado

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
registro = logging.getLogger("medaudit")


def _terminar_pendientes(pendientes: list[tuple[str | None, str, dict | None]]) -> None:
    for base_datos, carga_id, equivalencias in pendientes:
        db = database.fabrica_de(base_datos)()
        try:
            cargas.enriquecer(db, carga_id, equivalencias)
        except Exception:
            registro.exception("No se pudo retomar la carga %s", carga_id)
        finally:
            db.close()


def _preparar_clinicas() -> list[tuple[str | None, str, dict | None]]:
    """Cuentas, esquema de cada clínica y cargas que quedaron a medias."""
    database.inicializar_control()
    database.inicializar_bd()
    control = database.SesionLocal()
    try:
        cuentas.asegurar_demo(control)
        clinicas = [
            (org.slug, org.base_datos, cuentas.ajustes_de(org).get("equivalencias"))
            for org in control.scalars(select(Organizacion))
        ]
    finally:
        control.close()

    pendientes = []
    for slug, base_datos, equivalencias in clinicas:
        try:
            database.inicializar_bd(base_datos)
            db = database.fabrica_de(base_datos)()
            try:
                ids = cargas.recuperar_interrumpidas(db)
                pendientes += [(base_datos, carga_id, equivalencias) for carga_id in ids]
            finally:
                db.close()
        except Exception:
            # Una clínica con problemas no puede dejar a las demás sin servicio.
            registro.exception("No se pudo preparar la clínica %s", slug)
    return pendientes


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa las bases y carga la demostración si está vacía."""
    pendientes = _preparar_clinicas()
    if settings.sembrar_demo and settings.seed_csv_path.exists():
        db = database.SesionLocal()
        try:
            if db.query(Validacion).count() == 0:
                sembrar_desde_csv_unificado(db, settings.seed_csv_path)
        finally:
            db.close()
    if pendientes:
        Thread(target=_terminar_pendientes, args=(pendientes,), daemon=True).start()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_publicos else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.docs_publicos else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/", response_model=RespuestaSalud, tags=["health"], include_in_schema=False)
@app.get("/health", response_model=RespuestaSalud, tags=["health"])
def salud_raiz() -> RespuestaSalud:
    try:
        with database.motor.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        registro.exception("La base de datos no responde")
        raise HTTPException(status_code=503, detail="La base de datos no responde") from exc
    return RespuestaSalud(status="ok", version=settings.app_version)
