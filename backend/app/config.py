from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Rutas base del proyecto
RAIZ_BACKEND = Path(__file__).resolve().parent.parent
RAIZ_PROYECTO = RAIZ_BACKEND.parent

# Dataset oficial del proyecto (única fuente de verdad para seed y estructura API)
CSV_UNIFICADO_OFICIAL = RAIZ_PROYECTO / "others" / "data" / "datos_unificados_validaciones.csv"


class Configuracion(BaseSettings):
    """Variables de configuración de la API."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Auditor Medico API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    database_url: str = f"sqlite:///{(RAIZ_BACKEND / 'storage' / 'auditoria.db').as_posix()}"
    storage_dir: Path = RAIZ_BACKEND / "storage"
    uploads_dir: Path = RAIZ_BACKEND / "storage" / "uploads"

    # Acceso
    sesion_horas: int = 12
    # La documentación interactiva describe toda la API: apagada salvo que se pida.
    docs_publicos: bool = False

    # Clínica de demostración: vive en la base principal y es la única con semilla.
    sembrar_demo: bool = True

    # Semilla inicial: siempre el CSV unificado en others/data/
    seed_csv_path: Path = CSV_UNIFICADO_OFICIAL

    # Modelos DL locales (Hugging Face)
    dl_model_path: Path = (
        RAIZ_BACKEND / "app" / "ml" / "models" / "sentence_similarity_spanish_es"
    )
    dl_model_repo: str = "hiiamsid/sentence_similarity_spanish_es"
    dl_distilbert_path: Path = (
        RAIZ_BACKEND / "app" / "ml" / "models" / "distilbert_base_multilingual_cased"
    )
    dl_distilbert_repo: str = "distilbert/distilbert-base-multilingual-cased"
    dl_beto_path: Path = (
        RAIZ_BACKEND / "app" / "ml" / "models" / "bert_base_spanish_wwm_uncased"
    )
    dl_beto_repo: str = "dccuchile/bert-base-spanish-wwm-uncased"
    dl_roberta_path: Path = (
        RAIZ_BACKEND / "app" / "ml" / "models" / "roberta_base_biomedical_clinical_es"
    )
    dl_roberta_repo: str = "PlanTL-GOB-ES/roberta-base-biomedical-clinical-es"

    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:4200",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:4200",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
        "https://auditor-medico-kamui.vercel.app",
        "https://capstone-auditor-medico.vercel.app",
        "https://med-audit.web.app",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _separar_cors(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v


settings = Configuracion()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
