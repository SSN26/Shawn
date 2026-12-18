"""Base interface and DTOs for institutional billing and posting adapters."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from sqlalchemy.orm import Session


@dataclass
class VerifiedBillItem:
    institution_id: str
    institution_name: str
    biller_id: str
    category: str
    account_reference: str
    account_label: str
    amount_due: Decimal
    currency: str
    supports_partial: bool = True
    outstanding_bill_id: str | None = None
    metadata: dict | None = None


@dataclass
class InstitutionPostingResult:
    posted: bool
    institution_receipt_ref: str
    utility_token: str | None = None
    message: str = "Posted successfully"


class InstitutionAdapter(Protocol):
    """Contract every school, council, utility, or business adapter must implement."""

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        account_reference: str | None = None,
        query_name: str | None = None,
    ) -> list[VerifiedBillItem]:
        ...

    def apply_payment(
        self,
        db: Session,
        *,
        institution_id: str,
        account_reference: str,
        amount: Decimal,
        currency: str,
        transaction_reference: str,
    ) -> InstitutionPostingResult:
        ...
