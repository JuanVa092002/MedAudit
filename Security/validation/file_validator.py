from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from Security.config.security_config import security_config


@dataclass(frozen=True)
class FileValidationResult:
    valid: bool
    errors: tuple[str, ...]


class FileValidator:

    def validate(
        self,
        filename: str | None,
        content: bytes,
        content_type: str | None = None,
    ) -> FileValidationResult:

        errors: list[str] = []

        # Nombre
        if not filename:
            errors.append("El archivo no tiene nombre.")

        else:
            if len(filename) > security_config.MAX_FILENAME_LENGTH:
                errors.append(
                    "El nombre del archivo supera la longitud máxima permitida."
                )

            if not security_config.ALLOW_HIDDEN_FILES and filename.startswith("."):
                errors.append(
                    "Los archivos ocultos no están permitidos."
                )

            # Evitar path traversal
            path = Path(filename)

            if path.name != filename:
                errors.append(
                    "El nombre del archivo contiene una ruta no permitida."
                )

            if ".." in Path(filename).parts:
                errors.append(
                    "El nombre del archivo contiene una ruta potencialmente peligrosa."
                )

        # Extensión
        extension = self._get_extension(filename)

        if extension is None:
            errors.append(
                "El archivo no tiene una extensión válida."
            )

        elif extension not in security_config.ALLOWED_EXTENSIONS:
            errors.append(
                "La extensión del archivo no está permitida."
            )

        # Tamaño
        if not content:
            errors.append(
                "El archivo está vacío."
            )

        elif len(content) > security_config.MAX_FILE_SIZE_BYTES:
            errors.append(
                "El archivo supera el tamaño máximo permitido."
            )

        # MIME type
        if content_type and content_type not in security_config.ALLOWED_MIME_TYPES:
            errors.append(
                "El tipo MIME del archivo no está permitido."
            )

        return FileValidationResult(
            valid=len(errors) == 0,
            errors=tuple(errors),
        )

    @staticmethod
    def _get_extension(filename: str | None) -> str | None:
        if not filename:
            return None

        suffix = Path(filename).suffix.lower()

        if not suffix:
            return None

        return suffix.lstrip(".")


file_validator = FileValidator()