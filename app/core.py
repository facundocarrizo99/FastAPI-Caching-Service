"""Application configuration and shared utilities."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///payload.db"
    # Simulated latency for the external transformer service (seconds)
    transformer_latency: float = 0.05

    model_config = {"env_prefix": ""}


settings = Settings()
