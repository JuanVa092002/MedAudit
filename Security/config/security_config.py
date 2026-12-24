from dataclasses import dataclass


@dataclass(frozen=True)
class SecurityConfig:
    
    # Archivos
    MAX_FILE_SIZE_BYTES: int = 50 * 1024 * 1024

    ALLOWED_EXTENSIONS: frozenset[str] = frozenset({
        "csv",
        "xlsx",
    })

    ALLOWED_MIME_TYPES: frozenset[str] = frozenset({
        "text/csv",
        "application/csv",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
    })

    # CSV
    MAX_ROWS: int = 500_000
    MAX_COLUMNS: int = 100

    # Nombres de archivos
    MAX_FILENAME_LENGTH: int = 255

    # Seguridad de nombres
    ALLOW_HIDDEN_FILES: bool = False


security_config = SecurityConfig()