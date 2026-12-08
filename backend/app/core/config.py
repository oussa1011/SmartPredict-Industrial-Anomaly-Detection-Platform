from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SmartPredict API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://localhost/smartpredict"
    secret_key: str = "development-only-change-me"
    model_path: str = "../ml/models/isolation_forest.joblib"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:4200"]

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
