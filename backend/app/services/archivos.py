"""Controles de nombre y tamaño con el módulo ``Security`` del repositorio."""

from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = str(Path(__file__).resolve().parents[3])
if _RAIZ not in sys.path:
    sys.path.append(_RAIZ)

from Security.config.security_config import security_config  # noqa: E402
from Security.validation.file_validator import file_validator  # noqa: E402

__all__ = ["security_config", "validar_nombre_y_tamano"]


def validar_nombre_y_tamano(nombre: str | None, contenido: bytes) -> None:
    """Lanza ``ValueError`` con un mensaje para el usuario si el archivo no sirve."""
    errores = list(file_validator.validate(nombre, contenido).errors)
    if not errores and not (nombre or "").lower().endswith((".csv", ".xlsx")):
        errores.append("Solo se aceptan archivos CSV o Excel (.xlsx).")
    if errores:
        raise ValueError(f"{nombre or 'Archivo'}: {' '.join(errores)}")
