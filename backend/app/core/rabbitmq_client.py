"""RabbitMQ asynchronous event bus with local durable queue fallback for testing."""

from __future__ import annotations

import json
import logging
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable

from app.core.config import get_settings


logger = logging.getLogger("shawn.events")


class ShawnEventBus:
    """Publishes payment, notification, reminder, and fraud events to RabbitMQ or local queue."""

    EXCHANGE = "shawn.events"

    def __init__(self) -> None:
        self._local_queue: deque[dict[str, Any]] = deque()
        self._handlers: dict[str, list[Callable[[dict[str, Any]], None]]] = {}

    def subscribe(self, routing_key: str, handler: Callable[[dict[str, Any]], None]) -> None:
        self._handlers.setdefault(routing_key, []).append(handler)

    def publish(self, routing_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        event = {
            "routing_key": routing_key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        settings = get_settings()
        if settings.rabbitmq_enabled:
            try:
                import pika

                params = pika.URLParameters(settings.rabbitmq_url)
                connection = pika.BlockingConnection(params)
                channel = connection.channel()
                channel.exchange_declare(exchange=self.EXCHANGE, exchange_type="topic", durable=True)
                channel.basic_publish(
                    exchange=self.EXCHANGE,
                    routing_key=routing_key,
                    body=json.dumps(event).encode("utf-8"),
                    properties=pika.BasicProperties(delivery_mode=2),
                )
                connection.close()
                return event
            except Exception as exc:
                logger.warning("RabbitMQ publish fallback to local queue: %s", exc)

        self._local_queue.append(event)
        for handler in self._handlers.get(routing_key, []):
            handler(event)
        return event

    def drain_local(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        while self._local_queue:
            events.append(self._local_queue.popleft())
        return events


event_bus = ShawnEventBus()
