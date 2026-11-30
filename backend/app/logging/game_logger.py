"""Small structured-ish logger that never records environment secrets."""

from __future__ import annotations

import logging
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_LOG_DIR = _ROOT / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)

_configured = False


def get_logger(name: str) -> logging.Logger:
    global _configured
    logger = logging.getLogger(name)
    if not _configured:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s | %(message)s", "%Y-%m-%dT%H:%M:%S"
        )
        handler.setFormatter(formatter)
        root = logging.getLogger("ai_game_master")
        root.setLevel(logging.INFO)
        root.addHandler(handler)
        try:
            file_handler = logging.FileHandler(_LOG_DIR / "game.log", encoding="utf-8")
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)
        except OSError:
            pass
        _configured = True
    return logging.getLogger(f"ai_game_master.{name}")
