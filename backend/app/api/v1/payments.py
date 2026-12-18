"""Payments, bills, accounts, receipts, reminders, insights, and webhook endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.intelligence.financial_insights import get_spending_and_cashflow_insights
from app.api.deps import enforce_rate_limit, get_current_user
from app.core.database import get_db, to_money
from app.integrations.directory_adapter import list_biller_catalog
from app.integrations.registry import lookup_verified_bills
from app.integrations.validation import validate_biller_account
from app.models.ai_voice import Notification, Reminder
from app.models.institutions import Institution
from app.models.payments import PaymentProvider, PaymentTransaction, Receipt
from app.models.users import User
from app.payments.engine import (
    PaymentError,
    authorize_and_execute_payment,
    cancel_payment_request,
    initiate_payment,
    process_provider_webhook,
)
from app.payments.pdf_receipt import generate_receipt_pdf
from app.schemas.all import (
    PaymentAuthorizeRequest,
    PaymentInitiateRequest,
    ReminderCreateRequest,
    ValidateAccountRequest,
)


router = APIRouter(tags=["Payments & Billing"], dependencies=[Depends(enforce_rate_limit)])


@router.get("/bills/catalog")
def get_biller_catalog(
    category: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    return {"billers": list_biller_catalog(db, category=category)}


@router.post("/bills/validate")
def api_validate_biller_account(
    payload: ValidateAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    res = validate_biller_account(
        db,
        institution_id=payload.institution_id,
        category=payload.category,
        account_reference=payload.account_reference,
        language=payload.language,
    )
    if not res["valid"]:
        raise HTTPException(status_code=400, detail=res["message"])
    return res


@router.get("/bills/outstanding")
def list_outstanding_bills(
    category: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    bills = lookup_verified_bills(db, user_id=current_user.id, category=category)
    return {
        "bills": [
            {
                "institution_id": b.institution_id,
                "institution_name": b.institution_name,
                "biller_id": b.biller_id,
                "category": b.category,
                "account_reference": b.account_reference,
                "account_label": b.account_label,
                "amount_due": str(b.amount_due),
                "currency": b.currency,
                "supports_partial": b.supports_partial,
                "outstanding_bill_id": b.outstanding_bill_id,
                "metadata": b.metadata or {},
            }
            for b in bills
        ]
    }


@router.get("/payments/providers")
def list_payment_providers(db: Session = Depends(get_db)) -> dict:
    providers = db.execute(select(PaymentProvider).where(PaymentProvider.is_active.is_(True))).scalars().all()
    return {
        "providers": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "provider_type": p.provider_type,
                "supported_currencies": p.supported_currencies.split(","),
                "is_sandbox": p.is_sandbox,
            }
            for p in providers
        ]
    }


@router.post("/payments/initiate")
def api_initiate_payment(
    payload: PaymentInitiateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        tx = initiate_payment(
            db,
            user=current_user,
            institution_id=payload.institution_id,
            biller_id=payload.biller_id,
            category=payload.category,
            account_reference=payload.account_reference,
            amount=payload.amount,
            currency=payload.currency,
            idempotency_key=payload.idempotency_key,
            provider_code=payload.provider_code,
            outstanding_bill_id=payload.outstanding_bill_id,
        )
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    inst = db.get(Institution, tx.institution_id)
    return {
        "transaction_id": tx.id,
        "transaction_reference": tx.transaction_reference,
        "recipient_institution": inst.name if inst else tx.institution_id,
        "account_reference": tx.account_reference,
        "category": tx.category,
        "amount": str(to_money(tx.amount)),
        "platform_fee": str(to_money(tx.platform_fee)),
        "total_payable": str(to_money(tx.total_payable)),
        "currency": tx.currency,
        "status": tx.status,
    }


@router.post("/payments/{transaction_id}/authorize")
def api_authorize_payment(
    transaction_id: str,
    payload: PaymentAuthorizeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        tx, receipt = authorize_and_execute_payment(
            db,
            user=current_user,
            transaction_id=transaction_id,
            pin=payload.pin,
            confirmed=payload.confirmed,
            mfa_code=payload.mfa_code,
            device_id=payload.device_id,
            ip_address=request.client.host if request.client else None,
            simulate_outcome=payload.simulate_outcome,
        )
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return {
        "transaction_id": tx.id,
        "transaction_reference": tx.transaction_reference,
        "status": tx.status,
        "provider_reference": tx.provider_reference,
        "failure_reason": tx.failure_reason,
        "amount": str(to_money(tx.amount)),
        "platform_fee": str(to_money(tx.platform_fee)),
        "total_payable": str(to_money(tx.total_payable)),
        "currency": tx.currency,
        "receipt": {
            "id": receipt.id,
            "receipt_number": receipt.receipt_number,
            "utility_token": receipt.utility_token,
            "verification_hash": receipt.verification_hash,
        }
        if receipt
        else None,
    }


@router.post("/payments/{transaction_id}/cancel")
def api_cancel_payment(
    transaction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        tx = cancel_payment_request(db, user=current_user, transaction_id=transaction_id)
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"transaction_id": tx.id, "transaction_reference": tx.transaction_reference, "status": tx.status}


@router.get("/payments/history")
def list_payment_history(
    limit: int = 25,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(
        select(PaymentTransaction)
        .where(PaymentTransaction.user_id == current_user.id)
        .order_by(PaymentTransaction.created_at.desc())
        .limit(min(100, limit))
    ).scalars().all()
    return {
        "transactions": [
            {
                "id": t.id,
                "transaction_reference": t.transaction_reference,
                "category": t.category,
                "account_reference": t.account_reference,
                "amount": str(to_money(t.amount)),
                "platform_fee": str(to_money(t.platform_fee)),
                "total_payable": str(to_money(t.total_payable)),
                "currency": t.currency,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in rows
        ]
    }


@router.get("/payments/{transaction_id}")
def get_payment_status(
    transaction_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    tx = db.get(PaymentTransaction, transaction_id)
    if not tx or tx.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    return {
        "id": tx.id,
        "transaction_reference": tx.transaction_reference,
        "status": tx.status,
        "amount": str(to_money(tx.amount)),
        "currency": tx.currency,
        "provider_reference": tx.provider_reference,
        "failure_reason": tx.failure_reason,
    }


@router.get("/receipts")
def list_receipts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(
        select(Receipt).where(Receipt.user_id == current_user.id).order_by(Receipt.created_at.desc())
    ).scalars().all()
    return {
        "receipts": [
            {
                "id": r.id,
                "receipt_number": r.receipt_number,
                "transaction_id": r.transaction_id,
                "amount": str(to_money(r.amount)),
                "currency": r.currency,
                "utility_token": r.utility_token,
                "verification_hash": r.verification_hash,
                "payload": json.loads(r.receipt_payload_json),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/receipts/{receipt_id}/pdf")
def download_receipt_pdf(
    receipt_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    r = db.get(Receipt, receipt_id)
    if not r or r.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    inst = db.get(Institution, r.institution_id)
    payload = json.loads(r.receipt_payload_json)
    pdf_bytes = generate_receipt_pdf(
        receipt_number=r.receipt_number,
        transaction_reference=str(payload.get("transaction_reference") or ""),
        provider_reference=str(payload.get("provider_reference") or ""),
        institution_name=inst.name if inst else r.institution_id,
        category=str(payload.get("category") or "payment"),
        account_reference=str(payload.get("account_reference") or ""),
        amount=str(payload.get("amount") or to_money(r.amount)),
        platform_fee=str(payload.get("platform_fee") or "0.00"),
        total_payable=str(payload.get("total_payable") or to_money(r.amount)),
        currency=r.currency,
        issued_at=str(payload.get("issued_at") or r.created_at.isoformat()),
        verification_hash=r.verification_hash,
        utility_token=r.utility_token,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="shawn-receipt-{r.receipt_number}.pdf"'},
    )


@router.get("/reminders")
def list_reminders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(Reminder).where(Reminder.user_id == current_user.id).order_by(Reminder.remind_at.asc())
    ).scalars().all()
    return {
        "reminders": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "expected_amount": str(to_money(r.expected_amount)) if r.expected_amount else None,
                "currency": r.currency,
                "remind_at": r.remind_at.isoformat(),
                "recurrence_rule": r.recurrence_rule,
                "status": r.status,
                "cancellation_policy": r.cancellation_policy,
            }
            for r in rows
        ]
    }


@router.post("/reminders", status_code=201)
def create_reminder(
    payload: ReminderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rem = Reminder(
        user_id=current_user.id,
        title=payload.title,
        category=payload.category,
        expected_amount=payload.expected_amount,
        currency=payload.currency,
        remind_at=payload.remind_at,
        recurrence_rule=payload.recurrence_rule,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    return {"id": rem.id, "title": rem.title, "status": rem.status, "cancellation_policy": rem.cancellation_policy}


@router.delete("/reminders/{reminder_id}")
def cancel_reminder(
    reminder_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rem = db.get(Reminder, reminder_id)
    if not rem or rem.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    rem.status = "cancelled"
    db.commit()
    return {"id": rem.id, "status": rem.status}


@router.get("/notifications")
def list_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(30)
    ).scalars().all()
    return {
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.get("/analytics/insights")
def get_analytics_insights(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return get_spending_and_cashflow_insights(db, user_id=current_user.id)


@router.post("/webhooks/providers/{provider_code}")
async def receive_provider_webhook(
    provider_code: str,
    request: Request,
    x_shawn_signature: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict:
    raw_body = await request.body()
    payload = json.loads(raw_body.decode("utf-8"))
    try:
        tx, receipt = process_provider_webhook(
            db,
            provider_code=provider_code,
            raw_body=raw_body,
            signature=x_shawn_signature,
            payload=payload,
        )
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return {
        "accepted": True,
        "transaction_reference": tx.transaction_reference,
        "status": tx.status,
        "receipt_number": receipt.receipt_number if receipt else None,
    }
