"""Dependencias de acceso: quién llama y a qué base de datos puede llegar."""

from collections.abc import Generator

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import SesionLocal, fabrica_de
from app.models.control import Usuario
from app.services.cuentas import usuario_de_token

_bearer = HTTPBearer(auto_error=False)


def obtener_control() -> Generator[Session, None, None]:
    """Sesión sobre la base principal (cuentas)."""
    db = SesionLocal()
    try:
        yield db
    finally:
        db.close()


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    control: Session = Depends(obtener_control),
) -> Usuario:
    usuario = usuario_de_token(control, credenciales.credentials) if credenciales else None
    if usuario is None:
        raise HTTPException(
            status_code=401,
            detail={"error_code": "SIN_SESION", "mensaje": "Inicia sesión para continuar."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return usuario


def solo_admin(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    if usuario.rol != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "SIN_PERMISO",
                "mensaje": "Esta acción es solo para administradores.",
            },
        )
    return usuario


def obtener_bd(usuario: Usuario = Depends(usuario_actual)) -> Generator[Session, None, None]:
    """Sesión sobre la base de la clínica del usuario. Sin sesión no hay datos."""
    db = fabrica_de(usuario.organizacion.base_datos)()
    try:
        yield db
    finally:
        db.close()
