"""Central registry resolving category / institution type to the proper integration adapter."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.integrations.business_adapter import BusinessAdapter
from app.integrations.directory_adapter import DirectoryBillerAdapter
from app.integrations.municipality_adapter import MunicipalityAdapter
from app.integrations.school_adapter import SchoolAdapter
from app.integrations.utility_adapter import UtilityAdapter


school_adapter = SchoolAdapter()
municipality_adapter = MunicipalityAdapter()
utility_adapter = UtilityAdapter()
business_adapter = BusinessAdapter()
directory_adapter = DirectoryBillerAdapter()


def lookup_verified_bills(
    db: Session,
    *,
    user_id: str,
    category: str | None = None,
    account_reference: str | None = None,
    query_name: str | None = None,
) -> list[VerifiedBillItem]:
    """Retrieve verified real-time balances across one or all institutional adapters."""
    results: list[VerifiedBillItem] = []
    if category in (None, "school_fees"):
        results.extend(school_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name))
    if category in (None, "council_rates"):
        results.extend(municipality_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name, bill_subtype="council_rates"))
    if category in (None, "electricity"):
        results.extend(utility_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name, utility_type="electricity"))
    if category in (None, "water"):
        results.extend(utility_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name, utility_type="water"))
        results.extend(municipality_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name, bill_subtype="water"))
    if category in (None, "wifi_internet"):
        results.extend(directory_adapter.lookup_accounts(db, user_id=user_id, category="wifi_internet", account_reference=account_reference, query_name=query_name))
    if category in (None, "insurance"):
        results.extend(directory_adapter.lookup_accounts(db, user_id=user_id, category="insurance", account_reference=account_reference, query_name=query_name))
    if category in (None, "business_invoice"):
        results.extend(business_adapter.lookup_accounts(db, user_id=user_id, account_reference=account_reference, query_name=query_name))
    return results


def post_payment_to_institution(
    db: Session,
    *,
    category: str,
    institution_id: str,
    account_reference: str,
    amount: Decimal,
    currency: str,
    transaction_reference: str,
) -> InstitutionPostingResult:
    """Post a verified, provider-confirmed settlement to the destination institution adapter."""
    if category == "school_fees":
        res = school_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
        if res.posted:
            return res
        return directory_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
    if category == "council_rates":
        res = municipality_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference, bill_subtype="council_rates")
        if res.posted:
            return res
        return directory_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
    if category in ("electricity", "water"):
        res = utility_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
        if not res.posted and category == "water":
            return municipality_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference, bill_subtype="water")
        return res
    if category in ("wifi_internet", "insurance"):
        return directory_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
    if category == "business_invoice":
        return business_adapter.apply_payment(db, institution_id=institution_id, account_reference=account_reference, amount=amount, currency=currency, transaction_reference=transaction_reference)
    return InstitutionPostingResult(posted=False, institution_receipt_ref="", message=f"Unsupported category: {category}")
