"""Municipality & City Council adapter (property rates and municipal water billing)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.models.billing import BillStatus, OutstandingBill
from app.models.institutions import Biller, Institution, Municipality, Property


class MunicipalityAdapter:
    """Adapter for council rates and property account lookups and settlements."""

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        account_reference: str | None = None,
        query_name: str | None = None,
        bill_subtype: str = "council_rates",
    ) -> list[VerifiedBillItem]:
        stmt = (
            select(Property, Municipality, Institution, Biller)
            .join(Municipality, Property.municipality_id == Municipality.id)
            .join(Institution, Municipality.institution_id == Institution.id)
            .join(Biller, Biller.institution_id == Institution.id)
            .where(Property.owner_user_id == user_id)
        )
        if account_reference:
            stmt = stmt.where(Property.account_number == account_reference.upper())

        rows = db.execute(stmt).all()
        items: list[VerifiedBillItem] = []
        for prop, muni, inst, biller in rows:
            if query_name and query_name.lower() not in muni.name.lower() and query_name.lower() not in prop.address.lower():
                continue
            if biller.category != bill_subtype and not (bill_subtype == "council_rates" and biller.category == "council_rates"):
                continue
            due = to_money(prop.water_balance if bill_subtype == "water" else prop.rates_balance)
            bill = db.execute(
                select(OutstandingBill).where(
                    OutstandingBill.user_id == user_id,
                    OutstandingBill.account_reference == prop.account_number,
                    OutstandingBill.category == bill_subtype,
                    OutstandingBill.status != BillStatus.PAID.value,
                )
            ).scalar_one_or_none()
            items.append(
                VerifiedBillItem(
                    institution_id=inst.id,
                    institution_name=muni.name,
                    biller_id=biller.id,
                    category=bill_subtype,
                    account_reference=prop.account_number,
                    account_label=f"{muni.name} - {prop.address} ({prop.account_number})",
                    amount_due=due,
                    currency=prop.currency,
                    supports_partial=biller.supports_partial_payment,
                    outstanding_bill_id=bill.id if bill else None,
                    metadata={"stand_number": prop.stand_number, "province": muni.province},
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
        bill_subtype: str = "council_rates",
    ) -> InstitutionPostingResult:
        muni = db.execute(select(Municipality).where(Municipality.institution_id == institution_id)).scalar_one_or_none()
        if not muni:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="Municipality not found")

        prop = db.execute(
            select(Property).where(
                Property.municipality_id == muni.id,
                Property.account_number == account_reference,
            )
        ).scalar_one_or_none()
        if not prop:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="Property account not found")

        paid = to_money(amount)
        if bill_subtype == "water":
            prop.water_balance = max(Decimal("0.00"), to_money(prop.water_balance) - paid)
            rem = prop.water_balance
        else:
            prop.rates_balance = max(Decimal("0.00"), to_money(prop.rates_balance) - paid)
            rem = prop.rates_balance

        return InstitutionPostingResult(
            posted=True,
            institution_receipt_ref=f"MUN-{muni.council_code}-{transaction_reference[-8:]}",
            message=f"Posted {paid} {currency} to {muni.name} account {prop.account_number}; remaining balance {rem} {currency}.",
        )
