"""Application settings loaded from environment variables.

Uses pydantic-settings for type-safe configuration with validation.
All env vars are prefixed with APP_ to avoid collisions with unrelated
environment variables (e.g., DATABASE_URL from a PaaS platform).
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///payload.db"
    transformer_latency: float = 0.05
    log_level: str = "INFO"

    model_config = {
        # Prefix prevents accidental leakage of unrelated env vars
        "env_prefix": "APP_",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()
