from __future__ import annotations

import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging.

    Uses a structured, single-line format that includes timestamp, level,
    logger name, and message. Calling repeatedly is safe (idempotent).
    """
    resolved_level = getattr(logging, level.upper(), logging.INFO)

    root = logging.getLogger()
    if root.handlers:
        # Avoid duplicate handlers when reloading in tests/dev.
        root.setLevel(resolved_level)
        for handler in root.handlers:
            handler.setLevel(resolved_level)
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(resolved_level)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    handler.setFormatter(formatter)

    root.setLevel(resolved_level)
    root.addHandler(handler)

    # Quiet noisy third-party loggers a bit.
    logging.getLogger("uvicorn.access").setLevel(max(resolved_level, logging.INFO))
    logging.getLogger("tensorflow").setLevel(logging.ERROR)
    logging.getLogger("absl").setLevel(logging.ERROR)
