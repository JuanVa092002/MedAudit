from fastapi import APIRouter

from app.config import settings
from app.schemas.health import RespuestaSalud

router = APIRouter()


@router.get("/health", response_model=RespuestaSalud)
def health() -> RespuestaSalud:
    return RespuestaSalud(status="ok", version=settings.app_version)
