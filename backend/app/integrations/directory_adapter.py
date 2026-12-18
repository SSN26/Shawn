"""Directory, WiFi/Internet (TelOne, Liquid Home, ZOL), and Insurance (CIMAS, Moonlight, Nyaradzo, Doves) adapters."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.models.billing import BillStatus, OutstandingBill
from app.models.common import OnboardingStatus
from app.models.institutions import Biller, Institution


class DirectoryBillerAdapter:
    """Adapter for WiFi/ISP, Insurance, and general directory-listed billers."""

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        category: str,
        account_reference: str | None = None,
        query_name: str | None = None,
    ) -> list[VerifiedBillItem]:
        bills_stmt = (
            select(OutstandingBill, Institution, Biller)
            .join(Institution, OutstandingBill.institution_id == Institution.id)
            .join(Biller, OutstandingBill.biller_id == Biller.id)
            .where(
                OutstandingBill.user_id == user_id,
                OutstandingBill.category == category,
                OutstandingBill.status != BillStatus.PAID.value,
            )
        )
        if account_reference:
            bills_stmt = bills_stmt.where(OutstandingBill.account_reference == account_reference.upper())

        rows = db.execute(bills_stmt).all()
        items: list[VerifiedBillItem] = []
        for bill, inst, biller in rows:
            if query_name and query_name.lower() not in inst.name.lower() and query_name.lower() not in biller.display_name.lower():
                continue
            items.append(
                VerifiedBillItem(
                    institution_id=inst.id,
                    institution_name=inst.name,
                    biller_id=biller.id,
                    category=category,
                    account_reference=bill.account_reference,
                    account_label=bill.account_label,
                    amount_due=to_money(bill.amount_due),
                    currency=bill.currency,
                    supports_partial=biller.supports_partial_payment,
                    outstanding_bill_id=bill.id,
                    metadata={"biller_code": biller.biller_code},
                )
            )
        return items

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
        inst = db.get(Institution, institution_id)
        code = inst.code if inst else "DIR"
        return InstitutionPostingResult(
            posted=True,
            institution_receipt_ref=f"{code[:6]}-{transaction_reference[-6:]}",
            message=f"Settled {to_money(amount)} {currency} for {inst.name if inst else institution_id} ({account_reference}).",
        )


def list_biller_catalog(db: Session, *, category: str | None = None) -> list[dict]:
    """Return all active catalog billers grouped/filterable by category (schools, councils, wifi, insurance, etc.)."""
    stmt = (
        select(Biller, Institution)
        .join(Institution, Biller.institution_id == Institution.id)
        .where(
            Biller.is_active.is_(True),
            Institution.onboarding_status == OnboardingStatus.ACTIVE.value,
        )
        .order_by(Biller.category.asc(), Biller.display_name.asc())
    )
    if category:
        stmt = stmt.where(Biller.category == category)

    rows = db.execute(stmt).all()
    return [
        {
            "biller_id": b.id,
            "biller_code": b.biller_code,
            "display_name": b.display_name,
            "category": b.category,
            "institution_id": inst.id,
            "institution_name": inst.name,
            "institution_type": inst.institution_type,
            "city": inst.city,
            "supports_partial": b.supports_partial_payment,
        }
        for b, inst in rows
    ]
