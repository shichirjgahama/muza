from __future__ import annotations

import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import APP_DIR, Settings

LOGGER_NAME = "muza"
LOG_FILE_NAME = "application.log"
MAX_BYTES = 1024 * 1024
BACKUP_COUNT = 3
FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


SECRET_KEY = (
    r"[A-Za-z_]*(?:token|password|passwd|pwd|secret|api_key|apikey|"
    r"authorization|client_id)"
)
SECRET_RE = re.compile(
    rf"(?i)({SECRET_KEY})([\"']?\s*[=:]\s*[\"']?)([^\s,;&\"'}}]+)"
)
BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")


def redact(text: str) -> str:

    if not text:
        return text
    text = BEARER_RE.sub("Bearer ***", text)
    return SECRET_RE.sub(lambda match: f"{match.group(1)}{match.group(2)}***", text)


class RedactingFormatter(logging.Formatter):

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def _level(value: str | int | None, default: int = logging.INFO) -> int:
    if isinstance(value, int):
        return value
    if not value:
        return default
    resolved = logging.getLevelName(str(value).upper())
    return resolved if isinstance(resolved, int) else default


def log_path(log_dir: Path | str | None = None) -> Path:

    if log_dir is not None:
        base = Path(log_dir)
    else:
        base = Path(os.getenv("MUZA_LOG_DIR") or APP_DIR / "logs")
    return base / LOG_FILE_NAME


def setup_logging(
    settings: Settings | None = None,
    *,
    component: str = "app",
    log_dir: Path | str | None = None,
    level: str | int | None = None,
) -> logging.Logger:

    logger = logging.getLogger(LOGGER_NAME)
    chosen = level
    if chosen is None and settings is not None:
        chosen = settings.log_level
    if chosen is None:
        chosen = os.getenv("MUZA_LOG_LEVEL", "INFO")
    logger.setLevel(_level(chosen))
    logger.propagate = False

    if log_dir is None and settings is not None:
        log_dir = settings.log_dir
    target = log_path(log_dir)
    for handler in logger.handlers:
        if getattr(handler, "_muza_path", None) == str(target):
            logger.debug("logger reused: component=%s", component)
            return logger

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            target,
            maxBytes=MAX_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
        )
    except OSError as exc:

        logger.addHandler(logging.NullHandler())
        logger.warning("log file is unavailable: %s", exc)
        return logger

    handler.setFormatter(RedactingFormatter(FORMAT, DATE_FORMAT))
    handler._muza_path = str(target)
    logger.addHandler(handler)
    logger.info("logger initialized: component=%s file=%s", component, target)
    return logger


def shutdown_logging() -> None:

    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        try:
            handler.flush()
        except (OSError, ValueError):
            pass
        if getattr(handler, "_muza_path", None):
            handler.close()
            logger.removeHandler(handler)
