from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Rutas base del proyecto
RAIZ_BACKEND = Path(__file__).resolve().parent.parent
RAIZ_PROYECTO = RAIZ_BACKEND.parent

# Dataset oficial del proyecto (única fuente de verdad para seed y estructura API)
CSV_UNIFICADO_OFICIAL = RAIZ_PROYECTO / "others" / "data" / "datos_unificados_validaciones.csv"

# Compatibilidad con imports existentes
BACKEND_ROOT = RAIZ_BACKEND
PROJECT_ROOT = RAIZ_PROYECTO


class Configuracion(BaseSettings):
    """Variables de configuración de la API."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Auditor Medico API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    database_url: str = f"sqlite:///{(RAIZ_BACKEND / 'storage' / 'auditoria.db').as_posix()}"
    storage_dir: Path = RAIZ_BACKEND / "storage"
    uploads_dir: Path = RAIZ_BACKEND / "storage" / "uploads"

    # Semilla inicial: siempre el CSV unificado en others/data/
    seed_csv_path: Path = CSV_UNIFICADO_OFICIAL

    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
    ]


settings = Configuracion()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
