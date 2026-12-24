from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.acceso import _bearer, obtener_control, usuario_actual
from app.models.control import Usuario
from app.services import cuentas

router = APIRouter()


class Credenciales(BaseModel):
    correo: str = Field(max_length=160)
    clave: str = Field(max_length=200)


class Perfil(BaseModel):
    correo: str
    nombre: str
    rol: str
    organizacion: str
    # El informe embebido de Analytics lee la base principal: solo es de la demostración.
    analytics: bool = False


class Ingreso(Perfil):
    token: str


def _perfil(usuario: Usuario) -> dict:
    org = usuario.organizacion
    return {
        "correo": usuario.correo,
        "nombre": usuario.nombre,
        "rol": usuario.rol,
        "organizacion": org.nombre,
        "analytics": org.slug == cuentas.SLUG_DEMO,
    }


@router.post("/ingresar", response_model=Ingreso)
def ingresar(datos: Credenciales, control: Session = Depends(obtener_control)) -> Ingreso:
    resultado = cuentas.iniciar_sesion(control, datos.correo, datos.clave)
    if not resultado:
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": "CREDENCIALES",
                "mensaje": "Correo o clave incorrectos. Tras varios intentos, espera 15 minutos.",
            },
        )
    token, usuario = resultado
    return Ingreso(token=token, **_perfil(usuario))


@router.get("/yo", response_model=Perfil)
def yo(usuario: Usuario = Depends(usuario_actual)) -> Perfil:
    return Perfil(**_perfil(usuario))


@router.post("/salir", status_code=204)
def salir(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    control: Session = Depends(obtener_control),
) -> None:
    if credenciales:
        cuentas.cerrar_sesion(control, credenciales.credentials)
