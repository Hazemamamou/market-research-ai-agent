import logging

from market_research.config import get_settings
from market_research.logging_config import configure_logging

logger = logging.getLogger(__name__)


def build_welcome_message(app_name: str) -> str:
    if not app_name.strip():
        raise ValueError("Application name cannot be empty")

    return f"{app_name} is ready."


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)

    logger.info("Starting application")
    logger.info("Environment: %s", settings.app_env)

    message = build_welcome_message(settings.app_name)
    print(message)


if __name__ == "__main__":
    main()
