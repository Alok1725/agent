"""Structured logs: one JSON object per line, so they can be searched and counted.

    {"time": "2026-12-16T21:05:11.402Z", "level": "info", "logger": "app.conversation",
     "event": "turn", "request_id": "3f9c...", "employee": "E102", "channel": "text",
     "outcome": "answered", "tools": ["get_leave_balance"], "seconds": 2.61}

Fields set with log_context (request id, employee, channel) are added to every line
written inside that block, so code deep inside, like the guardrails, need not be handed
them. Python's contextvars carry them across awaits and worker threads.

Privacy rule: never log what anyone said or was told. No message text, answers, ticket
summaries or emails; only ids, names of tools and layers, counts and timings.
"""

import json
import logging
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

_context: ContextVar[dict] = ContextVar("log_context", default={})


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        time = datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds")
        line = {
            "time": time.replace("+00:00", "Z"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": record.getMessage(),
            **_context.get(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            line["traceback"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str, ensure_ascii=False)


@contextmanager
def log_context(**fields):
    token = _context.set({**_context.get(), **fields})
    try:
        yield
    finally:
        _context.reset(token)


def log_event(
    logger: logging.Logger, event: str, level: int = logging.INFO, exc_info: bool = False, **fields
) -> None:
    """exc_info=True adds the traceback of the error being handled."""
    logger.log(level, event, exc_info=exc_info, extra={"fields": fields})


def setup_logging(level: int = logging.INFO) -> None:
    """JSON lines on stderr for everything, including the web server's own messages."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        server_logger = logging.getLogger(name)
        server_logger.handlers = []  # send them through the JSON handler above
        server_logger.propagate = True
    # Off: the app's own "request" line (app/api/request_log.py) replaces uvicorn's.
    access = logging.getLogger("uvicorn.access")
    access.handlers, access.propagate = [], False
    # Libraries that would otherwise log every HTTP call or their own start-up steps.
    for noisy in ("httpx", "httpx2", "httpcore", "mcp", "presidio-analyzer"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    # Warns on every Gemini call after a Groq one: expected, as the models take turns.
    logging.getLogger("langchain_google_genai").setLevel(logging.ERROR)
