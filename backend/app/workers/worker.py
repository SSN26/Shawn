"""Asynchronous background worker for Shawn payment events, reminders, and notifications."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.rabbitmq_client import event_bus
from app.models.ai_voice import Notification, Reminder


logger = logging.getLogger("shawn.worker")


def process_due_reminders(db: Session) -> int:
    """Emit in-app notifications for scheduled reminders whose trigger time has arrived."""
    now = datetime.now(timezone.utc)
    due = db.execute(
        select(Reminder).where(Reminder.status == "scheduled", Reminder.remind_at <= now)
    ).scalars().all()
    count = 0
    for rem in due:
        db.add(
            Notification(
                user_id=rem.user_id,
                channel="in_app",
                title=f"Payment Reminder: {rem.title}",
                message=(
                    f"Reminder for {rem.category.replace('_', ' ')}."
                    " Open $hawn to review the verified bill and authorize payment."
                ),
                category="reminder",
                sent_at=now,
            )
        )
        rem.status = "notified"
        event_bus.publish("reminder.dispatched", {"reminder_id": rem.id, "user_id": rem.user_id})
        count += 1
    db.commit()
    return count


def run_worker_cycle() -> dict:
    """Run one background maintenance cycle (invocable from cron/Kubernetes/worker loop)."""
    db = SessionLocal()
    try:
        rem_count = process_due_reminders(db)
        events = event_bus.drain_local()
        return {"reminders_dispatched": rem_count, "local_events_processed": len(events)}
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("Running Shawn background worker cycle: %s", run_worker_cycle())
