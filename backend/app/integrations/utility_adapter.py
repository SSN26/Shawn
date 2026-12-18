"""Utility payments adapter: ZESA/ZETDC prepaid electricity meter validation & token generation + Water."""

from __future__ import annotations

import hashlib
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.models.billing import BillStatus, OutstandingBill
from app.models.institutions import Biller, Institution, UtilityAccount


class UtilityAdapter:
    """Adapter for electricity (prepaid/postpaid) and water utility providers."""

    def validate_meter(self, db: Session, *, meter_number: str, utility_type: str = "electricity") -> UtilityAccount | None:
        return db.execute(
            select(UtilityAccount).where(
                UtilityAccount.meter_number == meter_number.upper(),
                UtilityAccount.utility_type == utility_type,
            )
        ).scalar_one_or_none()

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        account_reference: str | None = None,
        query_name: str | None = None,
        utility_type: str = "electricity",
    ) -> list[VerifiedBillItem]:
        stmt = (
            select(UtilityAccount, Institution, Biller)
            .join(Institution, UtilityAccount.institution_id == Institution.id)
            .join(Biller, Biller.institution_id == Institution.id)
            .where(UtilityAccount.utility_type == utility_type)
        )
        if account_reference:
            stmt = stmt.where(UtilityAccount.meter_number == account_reference.upper())
        else:
            stmt = stmt.where(UtilityAccount.user_id == user_id)

        rows = db.execute(stmt).all()
        items: list[VerifiedBillItem] = []
        for acct, inst, biller in rows:
            if query_name and query_name.lower() not in inst.name.lower() and query_name.lower() not in acct.account_holder_name.lower():
                continue
            bill = db.execute(
                select(OutstandingBill).where(
                    OutstandingBill.user_id == user_id,
                    OutstandingBill.account_reference == acct.meter_number,
                    OutstandingBill.status != BillStatus.PAID.value,
                )
            ).scalar_one_or_none()
            items.append(
                VerifiedBillItem(
                    institution_id=inst.id,
                    institution_name=inst.name,
                    biller_id=biller.id,
                    category=utility_type,
                    account_reference=acct.meter_number,
                    account_label=f"{inst.name} Meter {acct.meter_number} ({acct.account_holder_name})",
                    amount_due=to_money(acct.outstanding_balance),
                    currency=acct.currency,
                    supports_partial=biller.supports_partial_payment,
                    outstanding_bill_id=bill.id if bill else None,
                    metadata={"is_prepaid": acct.is_prepaid, "tariff_class": acct.tariff_class},
                )
            )
        return items

    @staticmethod
    def _generate_sandbox_sts_token(meter_number: str, transaction_reference: str) -> str:
        """Generate a formatted 20-digit sandbox STS-style token (explicitly sandbox-only)."""
        digest = hashlib.sha256(f"{meter_number}:{transaction_reference}".encode("utf-8")).hexdigest()
        digits = "".join(str(int(ch, 16) % 10) for ch in digest[:20])
        return "-".join(digits[i : i + 4] for i in range(0, 20, 4))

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
        acct = db.execute(
            select(UtilityAccount).where(
                UtilityAccount.institution_id == institution_id,
                UtilityAccount.meter_number == account_reference,
            )
        ).scalar_one_or_none()
        if not acct:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="Utility meter not found")

        paid = to_money(amount)
        token: str | None = None
        if acct.is_prepaid and acct.utility_type == "electricity":
            token = self._generate_sandbox_sts_token(acct.meter_number, transaction_reference)
            units_kwh = (paid / Decimal("0.14")).quantize(Decimal("0.01"))
            msg = f"Sandbox ZETDC Token generated ({units_kwh} kWh est.): {token}"
        else:
            acct.outstanding_balance = max(Decimal("0.00"), to_money(acct.outstanding_balance) - paid)
            msg = f"Applied {paid} {currency} to {acct.utility_type} account {acct.meter_number}; remaining {acct.outstanding_balance} {currency}."

        return InstitutionPostingResult(
            posted=True,
            institution_receipt_ref=f"UTL-{acct.meter_number}-{transaction_reference[-6:]}",
            utility_token=token,
            message=msg,
        )
