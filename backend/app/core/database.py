"""Conexión a base de datos (SQLite local o Postgres/Neon) y sesiones."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Clase base de SQLAlchemy para todos los modelos."""


def _es_sqlite(url: str) -> bool:
    return url.startswith("sqlite:")


def _crear_motor(url: str):
    """Crea el engine con opciones según el dialecto."""
    if _es_sqlite(url):
        return create_engine(url, connect_args={"check_same_thread": False})

    # Postgres / Neon: pool con pre-ping (conexiones idle se suspenden en Neon)
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


motor = _crear_motor(settings.database_url)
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
