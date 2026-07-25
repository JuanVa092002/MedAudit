from fastapi import APIRouter

from app.api.v1 import cargas, health, inferencia, modelos, validaciones

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(cargas.router, prefix="/cargas", tags=["cargas"])
api_router.include_router(validaciones.router, prefix="/validaciones", tags=["validaciones"])
api_router.include_router(inferencia.router, prefix="/inferencia", tags=["inferencia"])
api_router.include_router(modelos.router, prefix="/modelos", tags=["modelos"])
