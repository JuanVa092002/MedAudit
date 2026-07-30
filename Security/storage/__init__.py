from __future__ import annotations

from pathlib import Path


class SecureStorageError(ValueError):
    """Error producido al intentar almacenar un archivo de forma insegura."""


class SecureStorage:
    """Almacenamiento seguro de archivos asociados a una carga."""

    @staticmethod
    def save(
        upload_dir: Path,
        filename: str,
        content: bytes,
    ) -> Path:
        if not filename:
            raise SecureStorageError(
                "El archivo no tiene un nombre válido."
            )

        if not content:
            raise SecureStorageError(
                "No se puede almacenar un archivo vacío."
            )

        # El nombre recibido debe ser únicamente un nombre de archivo.
        path = Path(filename)

        if path.name != filename:
            raise SecureStorageError(
                "El nombre del archivo contiene una ruta no permitida."
            )

        if ".." in path.parts:
            raise SecureStorageError(
                "El nombre del archivo contiene una ruta potencialmente peligrosa."
            )

        # Resolver el directorio antes de construir la ruta final.
        base_dir = upload_dir.resolve()
        base_dir.mkdir(parents=True, exist_ok=True)

        destination = (base_dir / filename).resolve()

        # La ruta final debe permanecer dentro del directorio de la carga.
        try:
            destination.relative_to(base_dir)
        except ValueError as exc:
            raise SecureStorageError(
                "La ruta de almacenamiento está fuera del directorio permitido."
            ) from exc

        destination.write_bytes(content)

        return destination


secure_storage = SecureStorage()