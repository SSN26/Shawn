"""Billing, invoice, outstanding bill, subscription, and platform fee models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import BillStatus, MoneyType, UUIDTimestampMixin


class Invoice(Base, UUIDTimestampMixin):
    __tablename__ = "invoices"

    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    biller_id: Mapped[str] = mapped_column(ForeignKey("billers.id", ondelete="CASCADE"), nullable=False, index=True)
    payer_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    invoice_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    account_reference: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=BillStatus.UNPAID.value, nullable=False, index=True)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duplicate_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    items: Mapped[list[InvoiceItem]] = relationship(back_populates="invoice", cascade="all, delete-orphan")


class InvoiceItem(Base, UUIDTimestampMixin):
    __tablename__ = "invoice_items"

    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    item_code: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)

    invoice: Mapped[Invoice] = relationship(back_populates="items")


class OutstandingBill(Base, UUIDTimestampMixin):
    __tablename__ = "outstanding_bills"
    __table_args__ = (Index("ix_outstanding_bills_user_status", "user_id", "status"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    biller_id: Mapped[str] = mapped_column(ForeignKey("billers.id", ondelete="CASCADE"), nullable=False, index=True)
    invoice_id: Mapped[str | None] = mapped_column(ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)  # school_fees, council_rates, electricity, water, business_invoice
    account_reference: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    account_label: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    amount_due: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    minimum_payment: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("1.0000"), nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=BillStatus.UNPAID.value, nullable=False, index=True)


class Subscription(Base, UUIDTimestampMixin):
    __tablename__ = "subscriptions"

    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_name: Mapped[str] = mapped_column(String(64), nullable=False)  # starter, growth, enterprise
    monthly_fee: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformFee(Base, UUIDTimestampMixin):
    __tablename__ = "platform_fees"

    institution_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    percentage_rate: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)  # e.g., 1.5000 = 1.5%
    flat_fee: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    min_fee: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.2500"), nullable=False)
    max_fee: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("50.0000"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
