"""Typed API schemas with Decimal monetary validation (no floats)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    email: str
    username: str | None = Field(default=None, min_length=2, max_length=64, pattern="^[a-zA-Z0-9._-]+$")
    phone_number: str
    password: str | None = Field(default=None, min_length=6)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    pin: str = Field(min_length=4, max_length=6)
    preferred_language: str = Field(default="en", pattern="^(en|sn|nd|sw|fr|pt|de)$")
    consent_ai_training: bool = False

    @field_validator("email", "phone_number", "first_name", "last_name", "pin", mode="before")
    @classmethod
    def strip_text_fields(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, v: Any) -> Any:
        if not isinstance(v, str):
            return v
        cleaned = ".".join(v.strip().lower().split())
        return cleaned or None

    @field_validator("email")
    @classmethod
    def validate_email_basic(cls, v: str) -> str:
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return v

    @field_validator("pin")
    @classmethod
    def validate_pin_digits(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("PIN must contain only digits (4-6 numbers).")
        return v


class LoginRequest(BaseModel):
    identifier: str | None = None
    username: str | None = None
    phone_number: str | None = None
    email: str | None = None
    pin: str | None = None
    password: str | None = None
    device_fingerprint: str | None = None
    device_name: str | None = None
    platform: str = "web"

    @model_validator(mode="after")
    def validate_login_identifier(self) -> "LoginRequest":
        raw_id = (self.identifier or self.username or self.phone_number or self.email or "").strip()
        if not raw_id:
            raise ValueError("Provide a username, phone number, or email address to sign in.")
        if not (self.pin or self.password):
            raise ValueError("Provide your PIN or password to sign in.")
        return self


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class RefreshRequest(BaseModel):
    refresh_token: str


class SetPinRequest(BaseModel):
    current_password: str
    new_pin: str = Field(min_length=4, max_length=6)

    @field_validator("new_pin")
    @classmethod
    def validate_pin_digits(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("PIN must contain only digits.")
        return v


class MFAVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class ConsentUpdateRequest(BaseModel):
    consent_ai_training: bool
    consent_marketing: bool | None = None
    preferred_language: str | None = None


class PaymentInitiateRequest(BaseModel):
    institution_id: str
    biller_id: str
    category: str
    account_reference: str
    amount: Decimal = Field(gt=Decimal("0"))
    currency: str = "USD"
    idempotency_key: str = Field(min_length=6, max_length=128)
    provider_code: str = "paynow_sandbox"
    outstanding_bill_id: str | None = None


class ValidateAccountRequest(BaseModel):
    institution_id: str
    category: str
    account_reference: str = Field(min_length=3, max_length=64)
    language: str = "en"


class PaymentAuthorizeRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=6)
    confirmed: bool = True
    mfa_code: str | None = None
    device_id: str | None = None
    simulate_outcome: str | None = None  # Sandbox testing only


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    channel: str = "web"
    language: str | None = None


class ReminderCreateRequest(BaseModel):
    title: str
    category: str
    expected_amount: Decimal | None = None
    currency: str = "USD"
    remind_at: datetime
    recurrence_rule: str = "once"


class StudentCreateRequest(BaseModel):
    student_number: str
    first_name: str
    last_name: str
    grade_or_form: str
    fee_balance: Decimal = Field(ge=Decimal("0"))
    currency: str = "USD"
    guardian_email: str | None = None


class SchoolInvoiceCreateRequest(BaseModel):
    student_number: str
    description: str
    amount: Decimal = Field(gt=Decimal("0"))
    currency: str = "USD"
    due_date: datetime


class PropertyCreateRequest(BaseModel):
    account_number: str
    stand_number: str
    address: str
    property_category: str = "residential"
    rates_balance: Decimal = Field(ge=Decimal("0"))
    water_balance: Decimal = Field(ge=Decimal("0"))
    currency: str = "USD"
    owner_email: str | None = None


class BusinessInvoiceCreateRequest(BaseModel):
    invoice_number: str
    account_reference: str
    description: str
    amount: Decimal = Field(gt=Decimal("0"))
    currency: str = "USD"
    due_date: datetime
    payer_email: str | None = None


class InstitutionOnboardingRequest(BaseModel):
    code: str
    name: str
    institution_type: str = Field(pattern="^(school|municipality|utility|business)$")
    contact_email: str
    contact_phone: str
    city: str = "Harare"
    registration_number: str | None = None


class MakerCheckerCreateRequest(BaseModel):
    action_type: str
    resource_type: str
    resource_id: str
    payload: dict[str, Any] = Field(default_factory=dict)


class MakerCheckerDecisionRequest(BaseModel):
    approve: bool
    notes: str = ""


class FeeRuleUpdateRequest(BaseModel):
    institution_type: str
    currency: str = "USD"
    percentage_rate: Decimal = Field(ge=Decimal("0"))
    flat_fee: Decimal = Field(ge=Decimal("0"))
    min_fee: Decimal = Field(ge=Decimal("0"))
    max_fee: Decimal = Field(ge=Decimal("0"))


class RefundRequestBody(BaseModel):
    reason: str = Field(min_length=5, max_length=255)
