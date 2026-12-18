"""Institution, school, student, municipality, property, utility, business, and biller models."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import MoneyType, OnboardingStatus, UUIDTimestampMixin


class Institution(Base, UUIDTimestampMixin):
    __tablename__ = "institutions"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    institution_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    onboarding_status: Mapped[str] = mapped_column(
        String(32), default=OnboardingStatus.PENDING_REVIEW.value, nullable=False, index=True
    )
    registration_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    city: Mapped[str] = mapped_column(String(100), default="Harare", nullable=False)
    country: Mapped[str] = mapped_column(String(64), default="Zimbabwe", nullable=False)
    adapter_type: Mapped[str] = mapped_column(String(64), default="sandbox", nullable=False)
    api_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    api_credentials_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    settlement_account_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    institution_users: Mapped[list[InstitutionUser]] = relationship(
        back_populates="institution", cascade="all, delete-orphan"
    )
    billers: Mapped[list[Biller]] = relationship(back_populates="institution", cascade="all, delete-orphan")


class InstitutionUser(Base, UUIDTimestampMixin):
    __tablename__ = "institution_users"
    __table_args__ = (Index("ix_institution_users_unique", "institution_id", "user_id", unique=True),)

    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institutional_role: Mapped[str] = mapped_column(String(40), nullable=False)  # admin, bursar, viewer, finance
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    institution: Mapped[Institution] = relationship(back_populates="institution_users")


class School(Base, UUIDTimestampMixin):
    __tablename__ = "schools"

    institution_id: Mapped[str] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    school_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    school_level: Mapped[str] = mapped_column(String(32), default="secondary", nullable=False)  # primary, secondary, tertiary
    curriculum: Mapped[str] = mapped_column(String(64), default="ZIMSEC", nullable=False)
    current_term: Mapped[str] = mapped_column(String(32), default="Term 1 2027", nullable=False)
    default_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    tuition_fee_default: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    levy_fee_default: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)


class Student(Base, UUIDTimestampMixin):
    __tablename__ = "students"
    __table_args__ = (Index("ix_students_school_number", "school_id", "student_number", unique=True),)

    school_id: Mapped[str] = mapped_column(ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    grade_or_form: Mapped[str] = mapped_column(String(32), nullable=False)
    fee_balance: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GuardianStudent(Base, UUIDTimestampMixin):
    __tablename__ = "guardian_students"
    __table_args__ = (Index("ix_guardian_students_unique", "guardian_id", "student_id", unique=True),)

    guardian_id: Mapped[str] = mapped_column(ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    is_primary_payer: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Municipality(Base, UUIDTimestampMixin):
    __tablename__ = "municipalities"

    institution_id: Mapped[str] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    council_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    province: Mapped[str] = mapped_column(String(100), nullable=False)
    supports_water_billing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_rates_billing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Property(Base, UUIDTimestampMixin):
    __tablename__ = "properties"
    __table_args__ = (Index("ix_properties_municipality_acct", "municipality_id", "account_number", unique=True),)

    municipality_id: Mapped[str] = mapped_column(
        ForeignKey("municipalities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    account_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    stand_number: Mapped[str] = mapped_column(String(64), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    property_category: Mapped[str] = mapped_column(String(40), default="residential", nullable=False)
    rates_balance: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    water_balance: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)


class UtilityAccount(Base, UUIDTimestampMixin):
    __tablename__ = "utility_accounts"
    __table_args__ = (Index("ix_utility_accounts_inst_meter", "institution_id", "meter_number", unique=True),)

    institution_id: Mapped[str] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    utility_type: Mapped[str] = mapped_column(String(32), nullable=False)  # electricity, water
    meter_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_holder_name: Mapped[str] = mapped_column(String(200), nullable=False)
    tariff_class: Mapped[str] = mapped_column(String(32), default="domestic", nullable=False)
    is_prepaid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    outstanding_balance: Mapped[Decimal] = mapped_column(MoneyType, default=Decimal("0.0000"), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)


class BusinessAccount(Base, UUIDTimestampMixin):
    __tablename__ = "business_accounts"

    institution_id: Mapped[str] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    merchant_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), default="services", nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    default_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)


class Biller(Base, UUIDTimestampMixin):
    __tablename__ = "billers"

    institution_id: Mapped[str] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    biller_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    supports_partial_payment: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    institution: Mapped[Institution] = relationship(back_populates="billers")
