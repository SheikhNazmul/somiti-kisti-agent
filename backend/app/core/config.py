from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    APP_NAME: str = "Somiti Kisti Agent"
    DEBUG: bool = False

    DB_HOST: str = "localhost"
    DB_PORT: int = 5433
    DB_USER: str = "postgres"
    DB_PASSWORD: SecretStr = SecretStr("postgres")
    DB_NAME: str = "somiti"
    DB_SCHEMA: str = "somiti"
    DB_SSL: bool = False

    JWT_SECRET: SecretStr
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    LLM_PROVIDER: str = "gemini"
    LLM_API_KEY: SecretStr
    LLM_MODEL: str = "gemini-3.5-flash-lite"

    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = 768
    # "gemini" calls the Google API (the live service). "local" calls a
    # self-hosted embedding service over HTTP (see EMBEDDING_URL) — the
    # docker-compose stack starts one, so a fresh clone needs no API key
    # for embeddings.
    EMBEDDING_PROVIDER: str = "gemini"
    EMBEDDING_URL: str = "http://localhost:8080"
    RAG_TOP_K: int = 4
    RAG_MAX_DISTANCE: float = 0.5

    # When false, the startup seed creates only the user accounts and
    # leaves the business tables as they are. The live service runs
    # with false so real data entered by hand is never mixed with demo
    # data; local runs keep the default true and get the demo data.
    SEED_DEMO_DATA: bool = True

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return value

    @property
    def LLM_API_KEY_VALUE(self) -> str:
        return self.LLM_API_KEY.get_secret_value()

    @property
    def DATABASE_URL(self) -> URL:        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD.get_secret_value(),
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        )

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()