"""Structured JSON logging and Prometheus metrics for Shawn observability."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from prometheus_client import Counter, Histogram


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter suitable for Loki / ELK / CloudWatch ingestion."""

    def format(self, record: logging.LogRecord) -> str:
        log_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_record)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger("shawn")
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


PAYMENT_COUNTER = Counter(
    "shawn_payments_total",
    "Total payment transactions by final status and currency",
    ["status", "currency", "category"],
)

AI_INTENT_COUNTER = Counter(
    "shawn_ai_intents_total",
    "Total AI NLU classifications by intent and language",
    ["intent", "language", "confidence_band"],
)

VOICE_LATENCY = Histogram(
    "shawn_voice_pipeline_seconds",
    "End-to-end latency of Shawn voice processing pipeline",
    ["stage"],
)
