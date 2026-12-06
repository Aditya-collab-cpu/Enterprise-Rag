"""Typed application settings loaded from environment / .env.

Traces: BR-8 (fail closed), NFR secrets handling, CLAUDE.md "config-driven".
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "test", "staging", "prod"]
AuthMode = Literal["mock", "cognito"]

MOCK_AUTH_ALLOWED_ENVS = {"local", "test"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: AppEnv = "local"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "ragdb"
    postgres_user: str = "rag"
    postgres_password: SecretStr = SecretStr("")

    redis_url: str = "redis://127.0.0.1:6379/0"

    openai_api_key: SecretStr = SecretStr("")
    embedding_model: str = "text-embedding-3-small"

    auth_mode: AuthMode = "cognito"  # secure default: mock must be chosen explicitly

    health_check_timeout_s: float = 2.0

    @model_validator(mode="after")
    def _refuse_mock_auth_outside_dev(self) -> "Settings":
        """BR-8: the app refuses to start with mock auth outside local/test."""
        if self.auth_mode == "mock" and self.app_env not in MOCK_AUTH_ALLOWED_ENVS:
            raise ValueError(f"AUTH_MODE=mock is not allowed when APP_ENV={self.app_env}")
        return self

    @property
    def postgres_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} dbname={self.postgres_db} "
            f"user={self.postgres_user} password={self.postgres_password.get_secret_value()}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
