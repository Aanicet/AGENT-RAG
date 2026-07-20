import sys
from pathlib import Path

from loguru import logger

from app.core.config import settings


def configure_logging() -> None:
    logger.remove()

    logger.add(
        sys.stdout,
        level=settings.log_level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.add(
        log_dir / "app.jsonl",
        level=settings.log_level,
        serialize=True,
        rotation="50 MB",
        retention="30 days",
        compression="zip",
        enqueue=True,
    )

    logger.add(
        log_dir / "errors.jsonl",
        level="ERROR",
        serialize=True,
        rotation="20 MB",
        retention="90 days",
        compression="zip",
        enqueue=True,
    )


__all__ = ["logger", "configure_logging"]
