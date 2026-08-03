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
