"""Configuración compartida de pytest.

- Asegura que el paquete ``app`` sea importable desde cualquier CWD.
- Usa una BD SQLite temporal para no depender de ``storage/auditoria.db``.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_backend = str(_BACKEND_ROOT)
if _backend not in sys.path:
    sys.path.insert(0, _backend)

# Debe ejecutarse antes de importar ``app`` (settings/engine se crean al importar).
_TMP_DIR = Path(tempfile.mkdtemp(prefix="auditoria_pytest_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_DIR / 'test.db').as_posix()}"


# ---------------------------------------------------------------------------
# Sesión de prueba: la API no entrega datos sin ella.
# ---------------------------------------------------------------------------
CLAVE_PRUEBA = "clave-de-prueba-123"


def iniciar_sesion_prueba(cliente, slug: str = "demo", correo: str = "admin@prueba.test",
                          rol: str = "admin") -> None:
    """Crea el usuario si falta y deja su token puesto en el cliente."""
    from app.core.database import SesionLocal
    from app.services import cuentas

    db = SesionLocal()
    try:
        cuentas.asegurar_demo(db)
        try:
            cuentas.crear_usuario(db, slug, correo, "Prueba", CLAVE_PRUEBA, rol)
        except cuentas.ErrorCuentas as exc:
            if "Ya existe un usuario" not in str(exc):
                raise
    finally:
        db.close()
    respuesta = cliente.post(
        "/api/v1/auth/ingresar", json={"correo": correo, "clave": CLAVE_PRUEBA}
    )
    assert respuesta.status_code == 200, respuesta.text
    cliente.headers["Authorization"] = f"Bearer {respuesta.json()['token']}"
