"""Payment provider, method, transaction, attempt, authorization, webhook, refund, settlement, reconciliation, and receipt models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import MoneyType, TransactionStatus, UUIDTimestampMixin


class PaymentProvider(Base, UUIDTimestampMixin):
    __tablename__ = "payment_providers"

    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)  # ecocash_sandbox, paynow_sandbox, zimswitch_sandbox
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(48), nullable=False)  # mobile_money, bank_rail, gateway
    supported_currencies: Mapped[str] = mapped_column(String(64), default="USD,ZiG", nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)


class PaymentMethod(Base, UUIDTimestampMixin):
    __tablename__ = "payment_methods"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("payment_providers.id", ondelete="RESTRICT"), nullable=False)
    method_type: Mapped[str] = mapped_column(String(32), nullable=False)  # mobile_money, bank_account, tokenized_card
    masked_identifier: Mapped[str] = mapped_column(String(64), nullable=False)  # e.g., +263 77 *** 1234 or **** 4242
    token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PaymentTransaction(Base, UUIDTimestampMixin):
    __tablename__ = "payment_transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_tx_positive_amount"),
        CheckConstraint("total_payable >= amount", name="ck_payment_tx_total_gte_amount"),
        Index("ix_payment_tx_user_created", "user_id", "created_at"),
    )

    transaction_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True)
    biller_id: Mapped[str] = mapped_column(ForeignKey("billers.id", ondelete="RESTRICT"), nullable=False)
    outstanding_bill_id: Mapped[str | None] = mapped_column(ForeignKey("outstanding_bills.id", ondelete="SET NULL"), nullable=True)
    payment_method_id: Mapped[str | None] = mapped_column(ForeignKey("payment_methods.id", ondelete="SET NULL"), nullable=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("payment_providers.id", ondelete="RESTRICT"), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)

    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    account_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    platform_fee: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    total_payable: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)

    status: Mapped[str] = mapped_column(
        String(32), default=TransactionStatus.CREATED.value, nullable=False, index=True
    )
    provider_reference: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    attempts: Mapped[list[PaymentAttempt]] = relationship(back_populates="transaction", cascade="all, delete-orphan")
    authorizations: Mapped[list[PaymentAuthorization]] = relationship(back_populates="transaction", cascade="all, delete-orphan")


class PaymentAttempt(Base, UUIDTimestampMixin):
    __tablename__ = "payment_attempts"

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_id: Mapped[str] = mapped_column(ForeignKey("payment_providers.id", ondelete="RESTRICT"), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provider_response_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    transaction: Mapped[PaymentTransaction] = relationship(back_populates="attempts")


class PaymentAuthorization(Base, UUIDTimestampMixin):
    __tablename__ = "payment_authorizations"

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    auth_method: Mapped[str] = mapped_column(String(32), nullable=False)  # pin, pin_plus_mfa, biometric_plus_pin
    mfa_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pin_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    device_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    summary_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    authorized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    transaction: Mapped[PaymentTransaction] = relationship(back_populates="authorizations")


class PaymentWebhook(Base, UUIDTimestampMixin):
    __tablename__ = "payment_webhooks"

    provider_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    transaction_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    event_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Refund(Base, UUIDTimestampMixin):
    __tablename__ = "refunds"

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    refund_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="REFUND_PENDING", nullable=False)
    initiated_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    approved_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class Settlement(Base, UUIDTimestampMixin):
    __tablename__ = "settlements"

    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True)
    settlement_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    net_amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Reconciliation(Base, UUIDTimestampMixin):
    __tablename__ = "reconciliations"

    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unmatched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_matched_amount: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    discrepancy_amount: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="reconciled", nullable=False)
    report_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class Receipt(Base, UUIDTimestampMixin):
    __tablename__ = "receipts"

    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("payment_transactions.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    receipt_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    utility_token: Mapped[str | None] = mapped_column(String(64), nullable=True)  # e.g., ZESA prepaid token
    verification_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    receipt_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
