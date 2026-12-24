"""Cuentas y accesos. Viven en la base principal, nunca junto a datos clínicos."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import BaseControl


def ahora() -> datetime:
    """UTC sin zona: así lo devuelven tanto SQLite como Postgres."""
    return datetime.now(UTC).replace(tzinfo=None)


class Organizacion(BaseControl):
    """Una clínica (o empresa) cliente."""

    __tablename__ = "organizaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(48), unique=True)
    nombre: Mapped[str] = mapped_column(Text)
    # Vacío = base principal (solo la clínica de demostración).
    base_datos: Mapped[str | None] = mapped_column(String(63), nullable=True)
    ajustes: Mapped[str | None] = mapped_column(Text, nullable=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creada: Mapped[datetime] = mapped_column(DateTime, default=ahora)


class Usuario(BaseControl):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    correo: Mapped[str] = mapped_column(String(160), unique=True)
    nombre: Mapped[str] = mapped_column(Text)
    clave_hash: Mapped[str] = mapped_column(Text)
    # admin = además puede borrar cargas y gestionar usuarios.
    rol: Mapped[str] = mapped_column(String(16), default="auditor")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    intentos_fallidos: Mapped[int] = mapped_column(Integer, default=0)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    creado: Mapped[datetime] = mapped_column(DateTime, default=ahora)

    organizacion = relationship(Organizacion, lazy="joined")


class Sesion(BaseControl):
    __tablename__ = "sesiones"

    # Solo se guarda el hash del token: una copia de la base no permite entrar.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    expira: Mapped[datetime] = mapped_column(DateTime)

    usuario = relationship(Usuario, lazy="joined")


class Actividad(BaseControl):
    """Quién hizo qué y cuándo (ingresos, cargas, descargas, borrados)."""

    __tablename__ = "actividad"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cuando: Mapped[datetime] = mapped_column(DateTime, default=ahora, index=True)
    organizacion_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    usuario: Mapped[str | None] = mapped_column(String(160), nullable=True)
    accion: Mapped[str] = mapped_column(String(48))
    detalle: Mapped[str | None] = mapped_column(Text, nullable=True)
