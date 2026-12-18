"""Intelligent Financial Services: analytics, cash-flow predictions, duplicate invoice & anomaly detection."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.models.ai_voice import Reminder
from app.models.billing import BillStatus, Invoice, OutstandingBill
from app.models.common import TransactionStatus
from app.models.payments import PaymentTransaction


def compute_invoice_duplicate_hash(
    *,
    institution_id: str,
    account_reference: str,
    total_amount: Decimal,
    currency: str,
    description: str,
) -> str:
    canonical = f"{institution_id}|{account_reference.upper()}|{to_money(total_amount)}|{currency}|{description.strip().lower()}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def detect_duplicate_invoice(
    db: Session,
    *,
    institution_id: str,
    account_reference: str,
    total_amount: Decimal,
    currency: str,
    description: str,
) -> Invoice | None:
    dup_hash = compute_invoice_duplicate_hash(
        institution_id=institution_id,
        account_reference=account_reference,
        total_amount=total_amount,
        currency=currency,
        description=description,
    )
    return db.execute(
        select(Invoice).where(
            Invoice.duplicate_hash == dup_hash,
            Invoice.status != BillStatus.CANCELLED.value,
        )
    ).scalars().first()


def get_spending_and_cashflow_insights(db: Session, *, user_id: str) -> dict[str, Any]:
    """Compute Decimal-accurate spending analytics, upcoming obligations, and predictions."""
    txs = db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.user_id == user_id,
            PaymentTransaction.status == TransactionStatus.SUCCESSFUL.value,
        )
        .order_by(PaymentTransaction.created_at.desc())
    ).scalars().all()

    by_category: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_currency: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    total_fees: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

    for tx in txs:
        amt = to_money(tx.amount)
        fee = to_money(tx.platform_fee)
        by_category[tx.category] += amt
        by_currency[tx.currency] += amt
        total_fees[tx.currency] += fee

    bills = db.execute(
        select(OutstandingBill).where(
            OutstandingBill.user_id == user_id,
            OutstandingBill.status != BillStatus.PAID.value,
            OutstandingBill.status != BillStatus.CANCELLED.value,
        )
    ).scalars().all()

    upcoming_obligations: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    overdue_count = 0
    now = datetime.now(timezone.utc)
    for bill in bills:
        upcoming_obligations[bill.currency] += to_money(bill.amount_due)
        due = bill.due_date.replace(tzinfo=timezone.utc) if bill.due_date.tzinfo is None else bill.due_date
        if due < now:
            overdue_count += 1

    reminders = db.execute(
        select(Reminder).where(
            Reminder.user_id == user_id,
            Reminder.status == "scheduled",
            Reminder.remind_at <= now + timedelta(days=35),
        )
    ).scalars().all()

    projected_30d: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for ccy, amt in upcoming_obligations.items():
        projected_30d[ccy] += amt
    for rem in reminders:
        if rem.expected_amount:
            projected_30d[rem.currency] += to_money(rem.expected_amount)

    return {
        "completed_transaction_count": len(txs),
        "spend_by_category": {k: str(to_money(v)) for k, v in by_category.items()},
        "spend_by_currency": {k: str(to_money(v)) for k, v in by_currency.items()},
        "fees_by_currency": {k: str(to_money(v)) for k, v in total_fees.items()},
        "outstanding_bill_count": len(bills),
        "overdue_bill_count": overdue_count,
        "upcoming_obligations_by_currency": {k: str(to_money(v)) for k, v in upcoming_obligations.items()},
        "projected_30d_outflow_by_currency": {k: str(to_money(v)) for k, v in projected_30d.items()},
        "upcoming_reminders_count": len(reminders),
    }


def conversational_transaction_search(
    db: Session,
    *,
    user_id: str,
    query: str,
    limit: int = 10,
) -> list[PaymentTransaction]:
    """Search user transaction history by category, reference, account, or currency."""
    q = query.lower()
    stmt = (
        select(PaymentTransaction)
        .where(PaymentTransaction.user_id == user_id)
        .order_by(PaymentTransaction.created_at.desc())
    )
    rows = db.execute(stmt).scalars().all()
    filtered: list[PaymentTransaction] = []
    for tx in rows:
        haystack = f"{tx.transaction_reference} {tx.category} {tx.account_reference} {tx.currency} {tx.status}".lower()
        if any(word in haystack for word in q.split() if len(word) >= 3) or "last" in q or "recent" in q or "history" in q or "all" in q:
            filtered.append(tx)
        if len(filtered) >= limit:
            break
    return filtered or rows[: min(5, limit)]
