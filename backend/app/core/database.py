"""Conexión a SQLite y sesiones de base de datos."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Clase base de SQLAlchemy para todos los modelos."""


motor = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)
SesionLocal = sessionmaker(bind=motor, autoflush=False, autocommit=False)

# Alias legible en español (nombre histórico usado por FastAPI Depends)
engine = motor


def obtener_sesion_bd() -> Generator[Session, None, None]:
    """Dependencia FastAPI: abre y cierra una sesión por request."""
    db = SesionLocal()
    try:
        yield db
    finally:
        db.close()


def inicializar_bd() -> None:
    """Crea las tablas si no existen."""
    from app.models import carga, prediccion, validacion  # noqa: F401

    Base.metadata.create_all(bind=motor)
