from fastapi import APIRouter, Depends

from app.api.acceso import usuario_actual
from app.api.v1 import auth, cargas, health, validaciones

# Todo lo que toca datos exige sesión, aunque una ruta nueva olvide pedirla.
_con_sesion = [Depends(usuario_actual)]

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(
    cargas.router, prefix="/cargas", tags=["cargas"], dependencies=_con_sesion
)
api_router.include_router(
    validaciones.router,
    prefix="/validaciones",
    tags=["validaciones"],
    dependencies=_con_sesion,
)
