"""Shared SQLAlchemy column types, mixins, and canonical financial enums."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column


MoneyType = Numeric(18, 4)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class UUIDTimestampMixin:
    """UUID primary key + UTC audit timestamps."""

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class UserRole(str, enum.Enum):
    CITIZEN = "citizen"
    SCHOOL_ADMIN = "school_admin"
    SCHOOL_BURSAR = "school_bursar"
    COUNCIL_ADMIN = "council_admin"
    COUNCIL_BILLING = "council_billing"
    BUSINESS_ADMIN = "business_admin"
    BUSINESS_FINANCE = "business_finance"
    HQ_ANALYST = "hq_analyst"
    HQ_CHECKER = "hq_checker"
    HQ_SUPERADMIN = "hq_superadmin"


class InstitutionType(str, enum.Enum):
    SCHOOL = "school"
    MUNICIPALITY = "municipality"
    UTILITY = "utility"
    BUSINESS = "business"


class OnboardingStatus(str, enum.Enum):
    PENDING_REVIEW = "pending_review"
    MAKER_APPROVED = "maker_approved"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


class TransactionStatus(str, enum.Enum):
    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    AWAITING_AUTHORIZATION = "AWAITING_AUTHORIZATION"
    AUTHORIZED = "AUTHORIZED"
    PROCESSING = "PROCESSING"
    SUCCESSFUL = "SUCCESSFUL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    REVERSED = "REVERSED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"


class BillStatus(str, enum.Enum):
    UNPAID = "unpaid"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"
