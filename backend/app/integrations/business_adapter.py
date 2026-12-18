"""Business & supplier invoice integration adapter."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.models.billing import BillStatus, Invoice, OutstandingBill
from app.models.institutions import Biller, BusinessAccount, Institution


class BusinessAdapter:
    """Adapter for retrieving and settling supplier and service-provider invoices."""

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        account_reference: str | None = None,
        query_name: str | None = None,
    ) -> list[VerifiedBillItem]:
        stmt = (
            select(Invoice, BusinessAccount, Institution, Biller)
            .join(Institution, Invoice.institution_id == Institution.id)
            .join(BusinessAccount, BusinessAccount.institution_id == Institution.id)
            .join(Biller, Invoice.biller_id == Biller.id)
            .where(Invoice.category == "business_invoice", Invoice.status != BillStatus.PAID.value)
        )
        if account_reference:
            stmt = stmt.where(Invoice.invoice_number == account_reference.upper())
        else:
            stmt = stmt.where(Invoice.payer_user_id == user_id)

        rows = db.execute(stmt).all()
        items: list[VerifiedBillItem] = []
        for inv, biz, inst, biller in rows:
            if query_name and query_name.lower() not in biz.business_name.lower():
                continue
            rem = max(Decimal("0.00"), to_money(inv.total_amount) - to_money(inv.paid_amount))
            bill = db.execute(
                select(OutstandingBill).where(OutstandingBill.invoice_id == inv.id)
            ).scalar_one_or_none()
            items.append(
                VerifiedBillItem(
                    institution_id=inst.id,
                    institution_name=biz.business_name,
                    biller_id=biller.id,
                    category="business_invoice",
                    account_reference=inv.invoice_number,
                    account_label=f"{biz.business_name} - {inv.invoice_number}: {inv.description}",
                    amount_due=rem,
                    currency=inv.currency,
                    supports_partial=biller.supports_partial_payment,
                    outstanding_bill_id=bill.id if bill else None,
                    metadata={"merchant_code": biz.merchant_code},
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
        inv = db.execute(
            select(Invoice).where(
                Invoice.institution_id == institution_id,
                Invoice.invoice_number == account_reference,
            )
        ).scalar_one_or_none()
        if not inv:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="Business invoice not found")

        paid = to_money(amount)
        inv.paid_amount = to_money(inv.paid_amount) + paid
        if inv.paid_amount >= to_money(inv.total_amount):
            inv.status = BillStatus.PAID.value
        else:
            inv.status = BillStatus.PARTIALLY_PAID.value
        return InstitutionPostingResult(
            posted=True,
            institution_receipt_ref=f"BIZ-{inv.invoice_number}-{transaction_reference[-6:]}",
            message=f"Settled {paid} {currency} on invoice {inv.invoice_number}.",
        )
