from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_ENV_FILE = AI_SERVICE_ROOT / ".env"


class Settings(BaseSettings):
    app_name: str = "Legal AI Agent - AI Service"
    service_token: str = "development-only-change-me"
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    database_url: str | None = None
    vector_db_path: str = "./data/chroma"
    embedding_model: str = "all-MiniLM-L6-v2"
    agent_core_v2_enabled: bool = False

    model_config = SettingsConfigDict(
        env_file=AI_SERVICE_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        validate_default=True,
    )

    @field_validator("vector_db_path", mode="before")
    @classmethod
    def resolve_vector_db_path(cls, value: object) -> str:
        configured = str(value or "").strip()
        path = Path(configured or ".").expanduser()
        if not path.is_absolute():
            path = AI_SERVICE_ROOT / path
        return str(path.resolve())


@lru_cache
def get_settings() -> Settings:
    return Settings()
