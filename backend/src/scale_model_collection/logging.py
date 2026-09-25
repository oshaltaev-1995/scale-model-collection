"""Secret-conscious structured logging baseline."""

import json
import logging
from datetime import UTC, datetime
from typing import Any

from scale_model_collection.request_id import request_id_context

SAFE_LOG_FIELDS = (
    "event",
    "job_id",
    "job_kind",
    "attempt",
    "max_attempts",
    "method",
    "route",
    "status_code",
    "duration_ms",
    "error_category",
    "operation",
)


class RequestContextFilter(logging.Filter):
    """Attach the current request ID without copying request data."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_context.get()
        return True


class JsonFormatter(logging.Formatter):
    """Emit a small allowlisted JSON log record."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        for field in SAFE_LOG_FIELDS:
            value = getattr(record, field, None)
            if isinstance(value, str | int | float | bool) or value is None:
                if value is not None:
                    payload[field] = value
        worker_id = getattr(record, "worker_id", None)
        if isinstance(worker_id, str) and worker_id:
            payload["worker_id"] = worker_id.rsplit(":", 1)[-1][-12:]
        if record.exc_info and record.exc_info[0]:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(*, level: str, use_json: bool) -> logging.Logger:
    """Configure one consistent application/root logging pipeline."""

    handler = logging.StreamHandler()
    handler.addFilter(RequestContextFilter())
    if use_json:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s [request_id=%(request_id)s] %(message)s"
            )
        )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    return logging.getLogger("scale_model_collection")
