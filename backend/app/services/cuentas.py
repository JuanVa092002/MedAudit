"""Clínicas, usuarios, sesiones y registro de actividad."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.database import borrar_base_de_datos, crear_base_de_datos
from app.models.control import Actividad, Organizacion, Sesion, Usuario, ahora

SLUG_DEMO = "demo"
ROLES = ("admin", "auditor")
LARGO_MINIMO_CLAVE = 10
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15

_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
_RE_SLUG = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")
_RE_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ErrorCuentas(ValueError):
    """Dato de cuenta inválido, con mensaje para quien administra."""


def _b64(datos: bytes) -> str:
    return base64.b64encode(datos).decode()


def cifrar_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    derivada = hashlib.scrypt(clave.encode(), salt=sal, **_SCRYPT)
    return f"scrypt${_b64(sal)}${_b64(derivada)}"


def clave_correcta(clave: str, guardada: str) -> bool:
    try:
        _, sal, esperada = guardada.split("$")
        derivada = hashlib.scrypt(clave.encode(), salt=base64.b64decode(sal), **_SCRYPT)
        return hmac.compare_digest(derivada, base64.b64decode(esperada))
    except ValueError:
        return False


# Se compara contra esto cuando el correo no existe, para tardar lo mismo.
_CLAVE_SENUELO = cifrar_clave(secrets.token_urlsafe(24))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def registrar(
    db: Session,
    accion: str,
    *,
    usuario: Usuario | None = None,
    organizacion_id: int | None = None,
    correo: str | None = None,
    detalle: str | None = None,
) -> None:
    db.add(
        Actividad(
            accion=accion,
            usuario=usuario.correo if usuario else correo,
            organizacion_id=usuario.organizacion_id if usuario else organizacion_id,
            detalle=detalle,
        )
    )
    db.commit()


def organizacion_por_slug(db: Session, slug: str) -> Organizacion | None:
    return db.scalar(select(Organizacion).where(Organizacion.slug == slug))


def asegurar_demo(db: Session) -> Organizacion:
    """La clínica de demostración usa la base principal y el informe actual."""
    demo = organizacion_por_slug(db, SLUG_DEMO)
    if demo:
        return demo
    demo = Organizacion(slug=SLUG_DEMO, nombre="Clínica de demostración")
    db.add(demo)
    db.commit()
    return demo


def crear_organizacion(db: Session, slug: str, nombre: str) -> Organizacion:
    slug = slug.strip().lower()
    if not _RE_SLUG.match(slug):
        raise ErrorCuentas("El identificador usa solo minúsculas, números y guion bajo.")
    if not nombre.strip():
        raise ErrorCuentas("Falta el nombre de la clínica.")
    if organizacion_por_slug(db, slug):
        raise ErrorCuentas(f"Ya existe una clínica con el identificador «{slug}».")
    base_datos = f"medaudit_{slug}"
    crear_base_de_datos(base_datos)
    org = Organizacion(slug=slug, nombre=nombre.strip(), base_datos=base_datos)
    db.add(org)
    db.commit()
    registrar(db, "clinica_creada", organizacion_id=org.id, detalle=slug)
    return org


def crear_usuario(
    db: Session, slug: str, correo: str, nombre: str, clave: str, rol: str = "auditor"
) -> Usuario:
    org = organizacion_por_slug(db, slug)
    if not org:
        raise ErrorCuentas(f"No existe la clínica «{slug}».")
    correo = correo.strip().lower()
    if not _RE_CORREO.match(correo):
        raise ErrorCuentas("El correo no es válido.")
    if rol not in ROLES:
        raise ErrorCuentas(f"El rol debe ser uno de: {', '.join(ROLES)}.")
    if len(clave) < LARGO_MINIMO_CLAVE:
        raise ErrorCuentas(f"La clave necesita al menos {LARGO_MINIMO_CLAVE} caracteres.")
    if db.scalar(select(Usuario).where(Usuario.correo == correo)):
        raise ErrorCuentas("Ya existe un usuario con ese correo.")
    usuario = Usuario(
        organizacion_id=org.id,
        correo=correo,
        nombre=nombre.strip() or correo,
        clave_hash=cifrar_clave(clave),
        rol=rol,
    )
    db.add(usuario)
    db.commit()
    registrar(db, "usuario_creado", organizacion_id=org.id, detalle=f"{correo} ({rol})")
    return usuario


def cerrar_sesiones_de(db: Session, usuario_id: int) -> None:
    db.query(Sesion).filter(Sesion.usuario_id == usuario_id).delete()
    db.commit()


def iniciar_sesion(db: Session, correo: str, clave: str) -> tuple[str, Usuario] | None:
    """Devuelve (token, usuario) o None. Bloquea tras varios intentos fallidos."""
    correo = correo.strip().lower()[:160]
    usuario = db.scalar(select(Usuario).where(Usuario.correo == correo))
    if not usuario:
        clave_correcta(clave, _CLAVE_SENUELO)
        registrar(db, "ingreso_fallido", correo=correo)
        return None

    bloqueado = usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora()
    valida = clave_correcta(clave, usuario.clave_hash)
    if bloqueado or not valida or not usuario.activo or not usuario.organizacion.activa:
        if not valida and not bloqueado:
            usuario.intentos_fallidos += 1
            if usuario.intentos_fallidos >= MAX_INTENTOS:
                usuario.bloqueado_hasta = ahora() + timedelta(minutes=MINUTOS_BLOQUEO)
                usuario.intentos_fallidos = 0
        registrar(db, "ingreso_fallido", usuario=usuario)
        return None

    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    db.query(Sesion).filter(Sesion.expira < ahora()).delete()
    token = secrets.token_urlsafe(32)
    db.add(
        Sesion(
            token_hash=_hash_token(token),
            usuario_id=usuario.id,
            expira=ahora() + timedelta(hours=settings.sesion_horas),
        )
    )
    registrar(db, "ingreso", usuario=usuario)
    return token, usuario


def usuario_de_token(db: Session, token: str) -> Usuario | None:
    sesion = db.get(Sesion, _hash_token(token))
    if not sesion or sesion.expira < ahora():
        return None
    usuario = sesion.usuario
    if not usuario.activo or not usuario.organizacion.activa:
        return None
    return usuario


def cerrar_sesion(db: Session, token: str) -> None:
    db.query(Sesion).filter(Sesion.token_hash == _hash_token(token)).delete()
    db.commit()


def restablecer_clave(db: Session, correo: str, nueva: str) -> None:
    usuario = db.scalar(select(Usuario).where(Usuario.correo == correo.strip().lower()))
    if not usuario:
        raise ErrorCuentas("No existe un usuario con ese correo.")
    if len(nueva) < LARGO_MINIMO_CLAVE:
        raise ErrorCuentas(f"La clave necesita al menos {LARGO_MINIMO_CLAVE} caracteres.")
    usuario.clave_hash = cifrar_clave(nueva)
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    db.commit()
    cerrar_sesiones_de(db, usuario.id)
    registrar(db, "clave_restablecida", usuario=usuario)


def desactivar_usuario(db: Session, correo: str) -> None:
    usuario = db.scalar(select(Usuario).where(Usuario.correo == correo.strip().lower()))
    if not usuario:
        raise ErrorCuentas("No existe un usuario con ese correo.")
    usuario.activo = False
    db.commit()
    cerrar_sesiones_de(db, usuario.id)
    registrar(db, "usuario_desactivado", usuario=usuario)


def ajustes_de(org: Organizacion) -> dict:
    return json.loads(org.ajustes) if org.ajustes else {}


def guardar_ajustes(db: Session, slug: str, ajustes: dict) -> None:
    org = organizacion_por_slug(db, slug)
    if not org:
        raise ErrorCuentas(f"No existe la clínica «{slug}».")
    desconocidas = set(ajustes) - {"columnas", "valores", "equivalencias"}
    if desconocidas:
        raise ErrorCuentas(f"Ajustes desconocidos: {', '.join(sorted(desconocidas))}.")
    org.ajustes = json.dumps(ajustes, ensure_ascii=False)
    db.commit()
    registrar(db, "ajustes_cambiados", organizacion_id=org.id)


def borrar_organizacion(db: Session, slug: str) -> None:
    """Elimina la clínica, sus usuarios y toda su base de datos."""
    org = organizacion_por_slug(db, slug)
    if not org or not org.base_datos:
        raise ErrorCuentas("No existe esa clínica (la de demostración no se puede borrar).")
    org_id, base_datos = org.id, org.base_datos
    for usuario in usuarios_de(db, org_id):
        cerrar_sesiones_de(db, usuario.id)
    db.query(Usuario).filter(Usuario.organizacion_id == org_id).delete()
    db.query(Organizacion).filter(Organizacion.id == org_id).delete()
    db.commit()
    borrar_base_de_datos(base_datos)
    registrar(db, "clinica_borrada", organizacion_id=org_id, detalle=slug)


def usuarios_de(db: Session, organizacion_id: int) -> list[Usuario]:
    return list(
        db.scalars(
            select(Usuario)
            .where(Usuario.organizacion_id == organizacion_id)
            .order_by(func.lower(Usuario.correo))
        )
    )
