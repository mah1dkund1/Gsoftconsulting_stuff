"""Write one JSON object per line to logs/game.jsonl. Same idea as Week 4, but to a file, to keep the game screen clean."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            **getattr(record, "data", {}),
        }
        return json.dumps(entry, default=str)


def setup_logging(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("game")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
