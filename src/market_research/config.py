import os
from dataclasses import dataclass
from typing import Literal

Environment = Literal["development", "test", "production"]


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str
    app_env: Environment
    log_level: str


def get_settings() -> Settings:
    app_name = os.getenv("APP_NAME", "Market Research AI Agent")
    app_env = os.getenv("APP_ENV", "development")

    if app_env not in ("development", "test", "production"):
        raise ValueError(f"Invalid APP_ENV: {app_env}")

    log_level = os.getenv("LOG_LEVEL", "INFO").upper()

    if log_level not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
        raise ValueError(f"Invalid LOG_LEVEL: {log_level}")

    return Settings(
        app_name=app_name,
        app_env=app_env,  # type: ignore[arg-type]
        log_level=log_level,
    )
