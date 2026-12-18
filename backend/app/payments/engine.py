"""Core Payment Processing Engine: initiation, fee calculation, authorization gate, settlement, webhooks, refunds."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import to_money
from app.core.logging import PAYMENT_COUNTER
from app.core.rabbitmq_client import event_bus
from app.core.redis_client import cache_client
from app.core.security import verify_secret, verify_totp, decrypt_secret, verify_webhook_signature
from app.integrations.registry import post_payment_to_institution
from app.models.ai_voice import Notification
from app.models.billing import BillStatus, OutstandingBill, PlatformFee
from app.models.institutions import Biller, Institution
from app.models.payments import (
    PaymentAttempt,
    PaymentAuthorization,
    PaymentProvider,
    PaymentTransaction,
    PaymentWebhook,
    Receipt,
    Refund,
    Settlement,
)
from app.models.common import OnboardingStatus, TransactionStatus
from app.models.security import AuditLog, FraudAlert
from app.models.users import User
from app.payments.providers import get_provider_adapter
from app.payments.state_machine import assert_transition


class PaymentError(ValueError):
    """Domain error in payment processing."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def compute_summary_hash(
    *,
    transaction_reference: str,
    institution_id: str,
    account_reference: str,
    amount: Decimal,
    currency: str,
    platform_fee: Decimal,
    total_payable: Decimal,
) -> str:
    canonical = f"{transaction_reference}|{institution_id}|{account_reference}|{to_money(amount)}|{currency}|{to_money(platform_fee)}|{to_money(total_payable)}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def calculate_platform_fee(
    db: Session,
    *,
    institution_type: str,
    currency: str,
    amount: Decimal,
) -> Decimal:
    """Compute platform fee using Decimal-only arithmetic against PlatformFee config."""
    fee_rule = db.execute(
        select(PlatformFee).where(
            PlatformFee.institution_type == institution_type,
            PlatformFee.currency == currency,
            PlatformFee.is_active.is_(True),
        )
    ).scalar_one_or_none()

    if fee_rule:
        pct = Decimal(str(fee_rule.percentage_rate)) / Decimal("100")
        raw_fee = (amount * pct) + Decimal(str(fee_rule.flat_fee))
        bounded = max(Decimal(str(fee_rule.min_fee)), min(Decimal(str(fee_rule.max_fee)), raw_fee))
        return bounded.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    settings = get_settings()
    pct = Decimal(settings.platform_fee_percent) / Decimal("100")
    min_fee = Decimal(settings.platform_fee_min_usd)
    raw_fee = amount * pct
    return max(min_fee, raw_fee).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _evaluate_fraud_risk(db: Session, *, user_id: str, amount: Decimal, currency: str, tx: PaymentTransaction) -> None:
    """Monitor velocity and unusual amount spikes, logging FraudAlerts when triggered."""
    settings = get_settings()
    threshold = Decimal(settings.high_value_alert_threshold_usd)
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    recent_count = db.execute(
        select(func.count(PaymentTransaction.id)).where(
            PaymentTransaction.user_id == user_id,
            PaymentTransaction.created_at >= one_hour_ago,
        )
    ).scalar_one()

    if recent_count >= 8:
        db.add(
            FraudAlert(
                user_id=user_id,
                transaction_id=tx.id,
                alert_type="velocity",
                severity="high",
                risk_score=0.82,
                reason=f"High transaction velocity: {recent_count} transactions within 1 hour.",
            )
        )
    if currency == "USD" and amount >= threshold:
        db.add(
            FraudAlert(
                user_id=user_id,
                transaction_id=tx.id,
                alert_type="unusual_amount",
                severity="medium",
                risk_score=0.68,
                reason=f"High-value payment {amount} {currency} meets/exceeds monitoring threshold ({threshold} USD).",
            )
        )


def initiate_payment(
    db: Session,
    *,
    user: User,
    institution_id: str,
    biller_id: str,
    category: str,
    account_reference: str,
    amount: Decimal,
    currency: str,
    idempotency_key: str,
    provider_code: str = "paynow_sandbox",
    payment_method_id: str | None = None,
    outstanding_bill_id: str | None = None,
    conversation_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentTransaction:
    """Create and validate a payment transaction up to AWAITING_AUTHORIZATION (idempotent)."""
    clean_amount = to_money(amount)
    if clean_amount <= Decimal("0.00"):
        raise PaymentError("Payment amount must be greater than zero.")

    settings = get_settings()
    if currency not in settings.supported_currencies:
        raise PaymentError(f"Unsupported currency '{currency}'. Supported: {settings.supported_currencies}")

    # Idempotency check (DB + Redis lock)
    existing = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        if existing.user_id != user.id:
            raise PaymentError("Idempotency key belongs to another user.", status_code=403)
        return existing

    lock_key = f"idem:init:{user.id}:{idempotency_key}"
    if not cache_client.acquire_lock(lock_key, ttl_seconds=15):
        raise PaymentError("Duplicate concurrent payment initiation detected.", status_code=409)

    try:
        inst = db.get(Institution, institution_id)
        if not inst or inst.onboarding_status != OnboardingStatus.ACTIVE.value:
            raise PaymentError("Destination institution is not active.", status_code=400)

        biller = db.get(Biller, biller_id)
        if not biller or not biller.is_active:
            raise PaymentError("Selected biller is inactive or invalid.", status_code=400)

        provider = db.execute(
            select(PaymentProvider).where(PaymentProvider.code == provider_code, PaymentProvider.is_active.is_(True))
        ).scalar_one_or_none()
        if not provider:
            provider = db.execute(select(PaymentProvider).where(PaymentProvider.is_active.is_(True))).scalars().first()
        if not provider:
            raise PaymentError("No active payment provider configured.", status_code=503)

        fee = calculate_platform_fee(db, institution_type=inst.institution_type, currency=currency, amount=clean_amount)
        total_payable = to_money(clean_amount + fee)
        tx_ref = f"SHN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"

        tx = PaymentTransaction(
            transaction_reference=tx_ref,
            idempotency_key=idempotency_key,
            user_id=user.id,
            institution_id=inst.id,
            biller_id=biller.id,
            outstanding_bill_id=outstanding_bill_id,
            payment_method_id=payment_method_id,
            provider_id=provider.id,
            conversation_id=conversation_id,
            category=category,
            account_reference=account_reference,
            currency=currency,
            amount=clean_amount,
            platform_fee=fee,
            total_payable=total_payable,
            status=TransactionStatus.CREATED.value,
            metadata_json=json.dumps(metadata or {}),
        )
        db.add(tx)
        db.flush()

        # CREATED -> VALIDATING -> AWAITING_AUTHORIZATION
        tx.status = assert_transition(tx.status, TransactionStatus.VALIDATING)
        _evaluate_fraud_risk(db, user_id=user.id, amount=clean_amount, currency=currency, tx=tx)
        tx.status = assert_transition(tx.status, TransactionStatus.AWAITING_AUTHORIZATION)

        db.add(
            AuditLog(
                actor_user_id=user.id,
                actor_role=user.role,
                action="payment.initiated",
                resource_type="payment_transaction",
                resource_id=tx.id,
                details_json=json.dumps({"reference": tx.transaction_reference, "amount": str(clean_amount), "currency": currency}),
            )
        )
        db.commit()
        db.refresh(tx)
        return tx
    finally:
        cache_client.release_lock(lock_key)


def _finalize_successful_transaction(
    db: Session,
    *,
    tx: PaymentTransaction,
    provider_reference: str,
    event_source: str,
) -> Receipt:
    """Apply institution posting, update outstanding bills, create receipt & settlement, emit events."""
    tx.status = assert_transition(tx.status, TransactionStatus.SUCCESSFUL)
    tx.provider_reference = provider_reference
    tx.completed_at = datetime.now(timezone.utc)

    posting = post_payment_to_institution(
        db,
        category=tx.category,
        institution_id=tx.institution_id,
        account_reference=tx.account_reference,
        amount=tx.amount,
        currency=tx.currency,
        transaction_reference=tx.transaction_reference,
    )

    if tx.outstanding_bill_id:
        bill = db.get(OutstandingBill, tx.outstanding_bill_id)
        if bill:
            remaining = max(Decimal("0.00"), to_money(bill.amount_due) - to_money(tx.amount))
            bill.amount_due = remaining
            bill.status = BillStatus.PAID.value if remaining == Decimal("0.00") else BillStatus.PARTIALLY_PAID.value

    receipt_number = f"RCP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"
    receipt_payload = {
        "receipt_number": receipt_number,
        "transaction_reference": tx.transaction_reference,
        "provider_reference": provider_reference,
        "account_reference": tx.account_reference,
        "category": tx.category,
        "amount": str(to_money(tx.amount)),
        "platform_fee": str(to_money(tx.platform_fee)),
        "total_payable": str(to_money(tx.total_payable)),
        "currency": tx.currency,
        "utility_token": posting.utility_token,
        "institution_receipt_ref": posting.institution_receipt_ref,
        "event_source": event_source,
        "issued_at": tx.completed_at.isoformat(),
    }
    verification_hash = hashlib.sha256(json.dumps(receipt_payload, sort_keys=True).encode("utf-8")).hexdigest()
    receipt = Receipt(
        transaction_id=tx.id,
        receipt_number=receipt_number,
        user_id=tx.user_id,
        institution_id=tx.institution_id,
        amount=tx.amount,
        currency=tx.currency,
        utility_token=posting.utility_token,
        verification_hash=verification_hash,
        receipt_payload_json=json.dumps(receipt_payload),
    )
    db.add(receipt)

    db.add(
        Settlement(
            institution_id=tx.institution_id,
            settlement_reference=f"STL-{secrets.token_hex(5).upper()}",
            currency=tx.currency,
            gross_amount=tx.total_payable,
            fee_amount=tx.platform_fee,
            net_amount=tx.amount,
            status="settled",
            settled_at=tx.completed_at,
        )
    )

    db.add(
        Notification(
            user_id=tx.user_id,
            channel="in_app",
            title=f"Payment Successful ({tx.transaction_reference})",
            message=f"Paid {to_money(tx.amount)} {tx.currency} for {tx.account_reference}. Receipt: {receipt_number}."
            + (f" Token: {posting.utility_token}" if posting.utility_token else ""),
            category="payment",
            sent_at=tx.completed_at,
        )
    )

    PAYMENT_COUNTER.labels(status="SUCCESSFUL", currency=tx.currency, category=tx.category).inc()
    event_bus.publish(
        "payment.succeeded",
        {
            "transaction_id": tx.id,
            "transaction_reference": tx.transaction_reference,
            "receipt_number": receipt_number,
            "amount": str(to_money(tx.amount)),
            "currency": tx.currency,
            "utility_token": posting.utility_token,
        },
    )
    return receipt


def authorize_and_execute_payment(
    db: Session,
    *,
    user: User,
    transaction_id: str,
    pin: str,
    confirmed: bool,
    mfa_code: str | None = None,
    device_id: str | None = None,
    ip_address: str | None = None,
    simulate_outcome: str | None = None,
) -> tuple[PaymentTransaction, Receipt | None]:
    """Verify explicit user authorization (PIN + optional MFA + explicit confirmation) and execute via PSP."""
    if not confirmed:
        raise PaymentError("Explicit user confirmation is required before payment execution.", status_code=400)

    tx = db.get(PaymentTransaction, transaction_id)
    if not tx:
        raise PaymentError("Transaction not found.", status_code=404)
    if tx.user_id != user.id:
        raise PaymentError("Not authorized to access this transaction.", status_code=403)

    if tx.status == TransactionStatus.SUCCESSFUL.value:
        existing_receipt = db.execute(select(Receipt).where(Receipt.transaction_id == tx.id)).scalar_one_or_none()
        return tx, existing_receipt
    if tx.status != TransactionStatus.AWAITING_AUTHORIZATION.value:
        raise PaymentError(f"Transaction is in state '{tx.status}' and cannot be authorized.", status_code=409)

    # Check PIN lockout
    now = datetime.now(timezone.utc)
    if user.pin_locked_until:
        locked_until = user.pin_locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise PaymentError("Payment PIN is temporarily locked due to repeated failed attempts.", status_code=423)

    if not user.pin_hash or not verify_secret(pin, user.pin_hash):
        user.pin_failed_attempts += 1
        settings = get_settings()
        if user.pin_failed_attempts >= settings.pin_max_failed_attempts:
            user.pin_locked_until = now + timedelta(minutes=settings.pin_lockout_minutes)
            db.add(
                FraudAlert(
                    user_id=user.id,
                    transaction_id=tx.id,
                    alert_type="pin_bruteforce",
                    severity="high",
                    risk_score=0.90,
                    reason="Maximum PIN attempts exceeded during payment authorization.",
                )
            )
        db.add(
            AuditLog(
                actor_user_id=user.id,
                actor_role=user.role,
                action="payment.authorization_failed",
                resource_type="payment_transaction",
                resource_id=tx.id,
                ip_address=ip_address,
                outcome="denied",
                details_json=json.dumps({"reason": "invalid_pin", "attempts": user.pin_failed_attempts}),
            )
        )
        db.commit()
        raise PaymentError("Invalid payment PIN.", status_code=401)

    # Verify MFA if enabled on account
    mfa_verified = False
    if user.mfa_enabled:
        if not mfa_code or not user.mfa_secret_encrypted:
            raise PaymentError("Multi-factor authentication code is required.", status_code=401)
        secret_b32 = decrypt_secret(user.mfa_secret_encrypted)
        if not verify_totp(secret_b32, mfa_code):
            raise PaymentError("Invalid MFA code.", status_code=401)
        mfa_verified = True

    # Reset failed PIN counter on success
    user.pin_failed_attempts = 0
    user.pin_locked_until = None

    exec_lock = f"exec:tx:{tx.id}"
    if not cache_client.acquire_lock(exec_lock, ttl_seconds=30):
        raise PaymentError("Payment execution already in progress.", status_code=409)

    try:
        summary_hash = compute_summary_hash(
            transaction_reference=tx.transaction_reference,
            institution_id=tx.institution_id,
            account_reference=tx.account_reference,
            amount=tx.amount,
            currency=tx.currency,
            platform_fee=tx.platform_fee,
            total_payable=tx.total_payable,
        )
        tx.status = assert_transition(tx.status, TransactionStatus.AUTHORIZED)
        tx.authorized_at = now
        db.add(
            PaymentAuthorization(
                transaction_id=tx.id,
                user_id=user.id,
                auth_method="pin_plus_mfa" if mfa_verified else "pin",
                mfa_verified=mfa_verified,
                pin_verified=True,
                device_id=device_id,
                ip_address=ip_address,
                summary_hash=summary_hash,
                authorized_at=now,
            )
        )

        tx.status = assert_transition(tx.status, TransactionStatus.PROCESSING)
        provider = db.get(PaymentProvider, tx.provider_id)
        adapter = get_provider_adapter(provider.code if provider else "paynow_sandbox")
        result = adapter.charge(
            transaction_reference=tx.transaction_reference,
            amount=tx.total_payable,
            currency=tx.currency,
            account_reference=tx.account_reference,
            simulate_outcome=simulate_outcome,
        )
        db.add(
            PaymentAttempt(
                transaction_id=tx.id,
                provider_id=tx.provider_id,
                attempt_number=1,
                status=result.status,
                provider_request_id=result.provider_reference,
                provider_response_code=result.response_code,
                provider_message=result.message,
            )
        )

        receipt: Receipt | None = None
        if result.status == "SUCCEEDED":
            receipt = _finalize_successful_transaction(
                db, tx=tx, provider_reference=result.provider_reference, event_source="synchronous_psp"
            )
        elif result.status == "FAILED":
            tx.status = assert_transition(tx.status, TransactionStatus.FAILED)
            tx.failure_reason = result.message
            PAYMENT_COUNTER.labels(status="FAILED", currency=tx.currency, category=tx.category).inc()
            event_bus.publish("payment.failed", {"transaction_id": tx.id, "reason": result.message})
        else:
            # PENDING_WEBHOOK: stays in PROCESSING until verified webhook confirms
            tx.provider_reference = result.provider_reference

        db.add(
            AuditLog(
                actor_user_id=user.id,
                actor_role=user.role,
                action="payment.executed",
                resource_type="payment_transaction",
                resource_id=tx.id,
                ip_address=ip_address,
                details_json=json.dumps({"status": tx.status, "provider_ref": result.provider_reference}),
            )
        )
        db.commit()
        db.refresh(tx)
        if receipt:
            db.refresh(receipt)
        return tx, receipt
    finally:
        cache_client.release_lock(exec_lock)


def process_provider_webhook(
    db: Session,
    *,
    provider_code: str,
    raw_body: bytes,
    signature: str,
    payload: dict[str, Any],
) -> tuple[PaymentTransaction, Receipt | None]:
    """Authenticate and idempotently process an asynchronous payment provider webhook."""
    sig_valid = verify_webhook_signature(raw_body, signature)
    event_id = str(payload.get("event_id") or "")
    tx_ref = str(payload.get("transaction_reference") or "")
    event_type = str(payload.get("event_type") or "")

    if not event_id or not tx_ref:
        raise PaymentError("Webhook missing required event_id or transaction_reference.", status_code=400)

    existing_hook = db.execute(select(PaymentWebhook).where(PaymentWebhook.event_id == event_id)).scalar_one_or_none()
    if existing_hook and existing_hook.processed:
        tx = db.execute(
            select(PaymentTransaction).where(PaymentTransaction.transaction_reference == tx_ref)
        ).scalar_one()
        receipt = db.execute(select(Receipt).where(Receipt.transaction_id == tx.id)).scalar_one_or_none()
        return tx, receipt

    hook = existing_hook or PaymentWebhook(
        provider_code=provider_code,
        transaction_reference=tx_ref,
        event_id=event_id,
        event_type=event_type,
        signature_valid=sig_valid,
        payload_json=raw_body.decode("utf-8", errors="replace"),
        processed=False,
    )
    if not existing_hook:
        db.add(hook)
        db.flush()

    if not sig_valid:
        db.add(
            FraudAlert(
                alert_type="invalid_webhook_signature",
                severity="critical",
                risk_score=0.95,
                reason=f"Rejected webhook {event_id} from {provider_code} due to invalid HMAC signature.",
            )
        )
        db.commit()
        raise PaymentError("Invalid webhook signature.", status_code=401)

    tx = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.transaction_reference == tx_ref)
    ).scalar_one_or_none()
    if not tx:
        raise PaymentError("Transaction referenced by webhook not found.", status_code=404)

    receipt: Receipt | None = None
    if tx.status == TransactionStatus.PROCESSING.value:
        if event_type in ("payment.succeeded", "SUCCEEDED"):
            receipt = _finalize_successful_transaction(
                db,
                tx=tx,
                provider_reference=str(payload.get("provider_reference") or tx.provider_reference or "WEBHOOK-CONFIRMED"),
                event_source="verified_webhook",
            )
        elif event_type in ("payment.failed", "FAILED"):
            tx.status = assert_transition(tx.status, TransactionStatus.FAILED)
            tx.failure_reason = str(payload.get("reason") or "Provider reported failure via webhook")
            PAYMENT_COUNTER.labels(status="FAILED", currency=tx.currency, category=tx.category).inc()

    hook.processed = True
    hook.processed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(tx)
    if receipt:
        db.refresh(receipt)
    return tx, receipt


def cancel_payment_request(db: Session, *, user: User, transaction_id: str) -> PaymentTransaction:
    """Cancel a payment request prior to PSP processing."""
    tx = db.get(PaymentTransaction, transaction_id)
    if not tx:
        raise PaymentError("Transaction not found.", status_code=404)
    if tx.user_id != user.id:
        raise PaymentError("Forbidden.", status_code=403)
    tx.status = assert_transition(tx.status, TransactionStatus.CANCELLED)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_role=user.role,
            action="payment.cancelled",
            resource_type="payment_transaction",
            resource_id=tx.id,
        )
    )
    db.commit()
    db.refresh(tx)
    return tx


def request_refund(db: Session, *, actor: User, transaction_id: str, reason: str) -> Refund:
    """Initiate a refund on a SUCCESSFUL transaction (moves transaction to REFUND_PENDING)."""
    tx = db.get(PaymentTransaction, transaction_id)
    if not tx:
        raise PaymentError("Transaction not found.", status_code=404)
    if tx.status != TransactionStatus.SUCCESSFUL.value:
        raise PaymentError("Only SUCCESSFUL transactions can be refunded.", status_code=409)

    tx.status = assert_transition(tx.status, TransactionStatus.REFUND_PENDING)
    refund = Refund(
        transaction_id=tx.id,
        refund_reference=f"RFN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}",
        amount=tx.amount,
        currency=tx.currency,
        reason=reason,
        status=TransactionStatus.REFUND_PENDING.value,
        initiated_by_user_id=actor.id,
    )
    db.add(refund)
    db.add(
        AuditLog(
            actor_user_id=actor.id,
            actor_role=actor.role,
            action="refund.requested",
            resource_type="payment_transaction",
            resource_id=tx.id,
            details_json=json.dumps({"reason": reason}),
        )
    )
    db.commit()
    db.refresh(refund)
    return refund


def approve_and_execute_refund(db: Session, *, checker: User, refund_id: str) -> Refund:
    """Checker approval executing refund via provider adapter (maker != checker)."""
    refund = db.get(Refund, refund_id)
    if not refund:
        raise PaymentError("Refund request not found.", status_code=404)
    if refund.initiated_by_user_id == checker.id:
        raise PaymentError("Maker-checker violation: initiator cannot approve their own refund.", status_code=403)
    if refund.status != TransactionStatus.REFUND_PENDING.value:
        raise PaymentError("Refund is not pending approval.", status_code=409)

    tx = db.get(PaymentTransaction, refund.transaction_id)
    provider = db.get(PaymentProvider, tx.provider_id) if tx else None
    adapter = get_provider_adapter(provider.code if provider else "paynow_sandbox")
    res = adapter.refund(
        provider_reference=tx.provider_reference or tx.transaction_reference,
        amount=refund.amount,
        currency=refund.currency,
    )
    if res.status == "SUCCEEDED" and tx:
        tx.status = assert_transition(tx.status, TransactionStatus.REFUNDED)
        refund.status = TransactionStatus.REFUNDED.value
        refund.approved_by_user_id = checker.id
    db.commit()
    db.refresh(refund)
    return refund
