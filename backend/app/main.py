from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config import settings
from app.core import database
from app.models.validacion import Validacion
from app.schemas.health import RespuestaSalud
from app.services.seed import sembrar_desde_csv_unificado


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa BD y carga datos semilla si está vacía."""
    database.inicializar_bd()
    db = database.SesionLocal()
    try:
        count = db.query(Validacion).count()
        if count == 0 and settings.seed_csv_path.exists():
            sembrar_desde_csv_unificado(db, settings.seed_csv_path)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/", response_model=RespuestaSalud, tags=["health"], include_in_schema=False)
@app.get("/health", response_model=RespuestaSalud, tags=["health"])
def salud_raiz() -> RespuestaSalud:
    return RespuestaSalud(status="ok", version=settings.app_version)
