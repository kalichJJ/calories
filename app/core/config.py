from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "Calorie Tracker API"
    environment: str = "local"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://calories:calories@localhost:5432/calories"
    jwt_secret: str = "unsafe-local-development-secret-change-me"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cookie_secure: bool = False
    sentry_dsn: str | None = None


settings = Settings()
