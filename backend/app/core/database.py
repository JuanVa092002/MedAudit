"""Conexión a base de datos (SQLite local o Postgres/Neon) y sesiones."""

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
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

# Columnas añadidas tras el esquema inicial (create_all no las altera).
# DDL booleans usan FALSE (Postgres); SQLite acepta FALSE como 0.
_COLUMNAS_EXTRA: dict[str, list[tuple[str, str]]] = {
    "validaciones": [
        ("diagnostico_no_relacionado", "BOOLEAN DEFAULT FALSE NOT NULL"),
        ("codigo_no_coincide", "BOOLEAN DEFAULT FALSE NOT NULL"),
        ("justificacion", "TEXT"),
        ("accion_recomendada", "TEXT"),
    ],
    "cargas": [
        ("ia_estado", "VARCHAR(32) DEFAULT 'lista' NOT NULL"),
        ("ia_mensaje", "TEXT"),
    ],
}


def _asegurar_columnas() -> None:
    """Añade columnas nuevas a tablas existentes (SQLite/Postgres)."""
    inspector = inspect(motor)
    tablas = set(inspector.get_table_names())
    with motor.begin() as conn:
        for tabla, columnas in _COLUMNAS_EXTRA.items():
            if tabla not in tablas:
                continue
            existentes = {col["name"] for col in inspector.get_columns(tabla)}
            for nombre, ddl in columnas:
                if nombre in existentes:
                    continue
                conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {ddl}"))


def obtener_sesion_bd() -> Generator[Session, None, None]:
    """Dependencia FastAPI: abre y cierra una sesión por request."""
    db = SesionLocal()
    try:
        yield db
    finally:
        db.close()


def inicializar_bd() -> None:
    """Crea las tablas si no existen y asegura columnas nuevas."""
    from app.models import carga, validacion  # noqa: F401

    Base.metadata.create_all(bind=motor)
    _asegurar_columnas()
