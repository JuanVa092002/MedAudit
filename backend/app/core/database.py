"""Conexión a base de datos (SQLite local o Postgres/Neon) y sesiones.

Cada clínica tiene **su propia base de datos**: una consulta mal escrita no puede
cruzar datos entre clínicas. La base principal (``DATABASE_URL``) guarda las
cuentas y los datos de la clínica de demostración.
"""

import logging
from collections.abc import Generator
from pathlib import Path
from threading import Lock

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

registro = logging.getLogger("medaudit.bd")


class Base(DeclarativeBase):
    """Tablas con los datos de una clínica."""


class BaseControl(DeclarativeBase):
    """Cuentas y accesos: solo existen en la base principal."""


def _es_sqlite(url: str) -> bool:
    return url.startswith("sqlite:")


def _crear_motor(url: str, *, reserva: int = 5) -> Engine:
    """Crea el engine con opciones según el dialecto."""
    if _es_sqlite(url):
        return create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

    # Postgres / Neon: pool con pre-ping (conexiones idle se suspenden en Neon)
    return create_engine(url, pool_pre_ping=True, pool_size=reserva, max_overflow=reserva * 2)


motor = _crear_motor(settings.database_url)
SesionLocal = sessionmaker(bind=motor, autoflush=False, autocommit=False)

# Alias legible en español (nombre histórico usado por FastAPI Depends)
engine = motor

_fabricas: dict[str, sessionmaker] = {}
_candado = Lock()


def url_de_clinica(base_datos: str) -> str:
    """URL de la base de una clínica, en el mismo servidor que la principal."""
    url = make_url(settings.database_url)
    if _es_sqlite(settings.database_url):
        carpeta = Path(url.database).parent
        return url.set(database=str(carpeta / f"{base_datos}.db")).render_as_string(False)
    return url.set(database=base_datos).render_as_string(hide_password=False)


def fabrica_de(base_datos: str | None) -> sessionmaker:
    """Fábrica de sesiones de una clínica (``None`` = base principal)."""
    if not base_datos:
        return SesionLocal
    with _candado:
        if base_datos not in _fabricas:
            propio = _crear_motor(url_de_clinica(base_datos), reserva=2)
            _fabricas[base_datos] = sessionmaker(bind=propio, autoflush=False, autocommit=False)
        return _fabricas[base_datos]


def crear_base_de_datos(base_datos: str) -> None:
    """Crea la base vacía de una clínica nueva."""
    if not _es_sqlite(settings.database_url):
        with motor.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            existe = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": base_datos}
            ).first()
            if not existe:
                # El nombre sale de un slug validado (solo [a-z0-9_]).
                conn.execute(text(f'CREATE DATABASE "{base_datos}"'))
    inicializar_bd(base_datos)


def borrar_base_de_datos(base_datos: str) -> None:
    """Elimina por completo los datos de una clínica."""
    fabrica = _fabricas.pop(base_datos, None)
    if fabrica:
        fabrica.kw["bind"].dispose()
    if _es_sqlite(settings.database_url):
        Path(make_url(url_de_clinica(base_datos)).database).unlink(missing_ok=True)
        return
    with motor.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{base_datos}" WITH (FORCE)'))


# Columnas añadidas tras el esquema inicial (create_all no las altera).
# DDL booleans usan FALSE (Postgres); SQLite acepta FALSE como 0.
_COLUMNAS_EXTRA: dict[str, list[tuple[str, str]]] = {
    "validaciones": [
        ("diagnostico_no_relacionado", "BOOLEAN DEFAULT FALSE NOT NULL"),
        ("codigo_no_coincide", "BOOLEAN DEFAULT FALSE NOT NULL"),
        ("justificacion", "TEXT"),
        ("accion_recomendada", "TEXT"),
        ("incompatible_sexo", "BOOLEAN DEFAULT FALSE NOT NULL"),
        ("advertencia_codigo", "TEXT"),
        ("valor_estimado", "FLOAT DEFAULT 0 NOT NULL"),
    ],
    "cargas": [
        ("ia_estado", "VARCHAR(32) DEFAULT 'lista' NOT NULL"),
        ("ia_mensaje", "TEXT"),
    ],
}


def _asegurar_columnas(destino: Engine) -> None:
    """Pone al día tablas creadas por versiones anteriores (SQLite/Postgres)."""
    inspector = inspect(destino)
    tablas = set(inspector.get_table_names())
    ampliar: list[tuple[str, str]] = []
    with destino.begin() as conn:
        for tabla, columnas in _COLUMNAS_EXTRA.items():
            if tabla not in tablas:
                continue
            existentes = {col["name"]: col for col in inspector.get_columns(tabla)}
            for nombre, ddl in columnas:
                if nombre not in existentes:
                    conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {ddl}"))
            for columna in Base.metadata.tables[tabla].columns:
                actual = existentes.get(columna.name)
                if actual and str(columna.type) == "TEXT" and getattr(actual["type"], "length", None):
                    ampliar.append((tabla, columna.name))

    # Los textos de otra clínica no caben en VARCHAR(32): pasan a TEXT. Una a una,
    # porque una vista externa sobre la tabla puede impedirlo y la API debe arrancar.
    if destino.dialect.name != "postgresql":
        return
    for tabla, columna in ampliar:
        try:
            with destino.begin() as conn:
                conn.execute(text(f"ALTER TABLE {tabla} ALTER COLUMN {columna} TYPE TEXT"))
        except SQLAlchemyError:
            registro.warning("No se pudo ampliar %s.%s", tabla, columna, exc_info=True)


def inicializar_bd(base_datos: str | None = None) -> None:
    """Crea las tablas de una clínica y las pone al día."""
    from app.models import carga, validacion  # noqa: F401

    destino = fabrica_de(base_datos).kw["bind"]
    Base.metadata.create_all(bind=destino)
    _asegurar_columnas(destino)


def inicializar_control() -> None:
    """Crea las tablas de cuentas en la base principal."""
    from app.models import control  # noqa: F401

    BaseControl.metadata.create_all(bind=motor)
