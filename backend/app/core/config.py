from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    APP_NAME: str = "Kisti Apa"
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
    # Optional base URL for Gemini API calls (chat + embeddings). Set
    # it when the host's own location is rejected by Google ("User
    # location is not supported") and the calls go through a proxy in
    # a supported region instead. Empty means call Google directly.
    GEMINI_BASE_URL: str = ""
    # Shared secret the Gemini proxy (see proxy/) expects in the
    # x-proxy-token header. Only used together with GEMINI_BASE_URL.
    GEMINI_PROXY_TOKEN: SecretStr = SecretStr("")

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

    # The owner (author) account is recognized by email, not by a flag
    # on the user row: the signed-in admin whose email matches
    # OWNER_EMAIL holds the owner powers — only that account can create
    # admin accounts or modify/deactivate an admin. The seed creates
    # the owner account with OWNER_PASSWORD; set a real value in .env
    # and change it after the first login. The default below exists
    # only so a fresh local clone can sign in once.
    OWNER_EMAIL: str = "sheikhnazmulislamnir@gmail.com"
    OWNER_PASSWORD: SecretStr
    # MCP over stdio has no login token, so its tools stay closed
    # unless this names the local user they may act as.
    MCP_STDIO_USER_EMAIL: str = ""

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        return value

    @property
    def LLM_API_KEY_VALUE(self) -> str:
        return self.LLM_API_KEY.get_secret_value()

    # SMS reminders (BulkSMSBD-style gateway). Empty key/sender means
    # reminders are not configured — nothing is sent.
    SMS_API_KEY: SecretStr = SecretStr("")
    SMS_SENDER_ID: str = ""
    SMS_API_URL: str = "https://api.bulksmsbd.net/api/smsapi"

    @property
    def SMS_API_KEY_VALUE(self) -> str:
        return self.SMS_API_KEY.get_secret_value()

    @property
    def SMS_CONFIGURED(self) -> bool:
        return bool(self.SMS_API_KEY_VALUE and self.SMS_SENDER_ID)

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