"""AI conversation, intent, entity, model versioning, dataset, notification, and reminder models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import MoneyType, UUIDTimestampMixin


class Conversation(Base, UUIDTimestampMixin):
    __tablename__ = "conversations"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), default="web", nullable=False)  # web, mobile, voice, whatsapp
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    workflow_state: Mapped[str] = mapped_column(String(48), default="IDLE", nullable=False)
    active_intent: Mapped[str | None] = mapped_column(String(64), nullable=True)
    context_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    messages: Mapped[list[ConversationMessage]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class ConversationMessage(Base, UUIDTimestampMixin):
    __tablename__ = "conversation_messages"

    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sender: Mapped[str] = mapped_column(String(16), nullable=False)  # user, assistant, system
    modality: Mapped[str] = mapped_column(String(16), default="text", nullable=False)  # text, voice
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    detected_intent: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    speech_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    entities_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    needs_human_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class AIIntent(Base, UUIDTimestampMixin):
    __tablename__ = "ai_intents"

    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    required_slots_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    requires_authorization: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AIEntity(Base, UUIDTimestampMixin):
    __tablename__ = "ai_entities"

    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    validation_pattern: Mapped[str | None] = mapped_column(String(255), nullable=True)


class AIModel(Base, UUIDTimestampMixin):
    __tablename__ = "ai_models"

    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)  # intent_classification, ner, anomaly_detection, stt, tts
    framework: Mapped[str] = mapped_column(String(64), nullable=False)  # scikit-learn, xgboost, pytorch, vosk, piper
    license_name: Mapped[str] = mapped_column(String(64), nullable=False)  # BSD-3, MIT, Apache-2.0
    commercial_use_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class AIModelVersion(Base, UUIDTimestampMixin):
    __tablename__ = "ai_model_versions"

    model_id: Mapped[str] = mapped_column(ForeignKey("ai_models.id", ondelete="CASCADE"), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    accuracy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    macro_f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.62, nullable=False)
    is_production: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evaluation_report_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class AITrainingDataset(Base, UUIDTimestampMixin):
    __tablename__ = "ai_training_datasets"

    dataset_name: Mapped[str] = mapped_column(String(128), nullable=False)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # synthetic, consented_anonymized
    languages: Mapped[str] = mapped_column(String(64), default="en,sn,nd", nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_anonymized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Notification(Base, UUIDTimestampMixin):
    __tablename__ = "notifications"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), default="in_app", nullable=False)  # in_app, email, sms, whatsapp, push
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="payment", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Reminder(Base, UUIDTimestampMixin):
    __tablename__ = "reminders"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    biller_id: Mapped[str | None] = mapped_column(ForeignKey("billers.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    expected_amount: Mapped[Decimal | None] = mapped_column(MoneyType, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    recurrence_rule: Mapped[str] = mapped_column(String(32), default="once", nullable=False)  # once, monthly, termly
    auto_pay_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancellation_policy: Mapped[str] = mapped_column(
        String(255),
        default="Cancel anytime at least 24 hours before scheduled execution; explicit authorization required unless pre-authorized.",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
