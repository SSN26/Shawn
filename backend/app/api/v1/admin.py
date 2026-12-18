"""HQ Platform Administration APIs with RBAC & Maker-Checker Dual Control."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit, require_roles
from app.core.database import get_db, to_money
from app.models.ai_voice import AIModelVersion, ConversationMessage
from app.models.billing import PlatformFee
from app.models.common import OnboardingStatus, TransactionStatus, UserRole
from app.models.institutions import Biller, Institution
from app.models.payments import PaymentProvider, PaymentTransaction, Refund
from app.models.security import AuditLog, FraudAlert, MakerCheckerRequest
from app.models.users import User
from app.payments.engine import PaymentError, approve_and_execute_refund, request_refund
from app.schemas.all import (
    FeeRuleUpdateRequest,
    InstitutionOnboardingRequest,
    MakerCheckerCreateRequest,
    MakerCheckerDecisionRequest,
    RefundRequestBody,
)


HQ_ROLES = (UserRole.HQ_SUPERADMIN.value, UserRole.HQ_CHECKER.value, UserRole.HQ_ANALYST.value)
router = APIRouter(prefix="/admin", tags=["HQ Administration"], dependencies=[Depends(enforce_rate_limit)])


@router.get("/dashboard")
def hq_dashboard(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    user_count = db.execute(select(func.count(User.id))).scalar_one()
    inst_count = db.execute(select(func.count(Institution.id))).scalar_one()
    tx_rows = db.execute(select(PaymentTransaction).order_by(PaymentTransaction.created_at.desc()).limit(50)).scalars().all()
    successful_revenue = sum(
        (to_money(t.platform_fee) for t in tx_rows if t.status == TransactionStatus.SUCCESSFUL.value),
        Decimal("0.00"),
    )
    successful_volume = sum(
        (to_money(t.amount) for t in tx_rows if t.status == TransactionStatus.SUCCESSFUL.value),
        Decimal("0.00"),
    )
    open_alerts = db.execute(select(func.count(FraudAlert.id)).where(FraudAlert.status == "open")).scalar_one()
    pending_mc = db.execute(
        select(func.count(MakerCheckerRequest.id)).where(MakerCheckerRequest.status == "pending")
    ).scalar_one()
    low_conf_msgs = db.execute(
        select(func.count(ConversationMessage.id)).where(ConversationMessage.needs_human_review.is_(True))
    ).scalar_one()
    active_model = db.execute(
        select(AIModelVersion).where(AIModelVersion.is_production.is_(True))
    ).scalars().first()

    return {
        "metrics": {
            "total_users": user_count,
            "total_institutions": inst_count,
            "recent_transaction_count": len(tx_rows),
            "platform_fee_revenue_usd": str(to_money(successful_revenue)),
            "settled_volume_usd": str(to_money(successful_volume)),
            "open_fraud_alerts": open_alerts,
            "pending_maker_checker_approvals": pending_mc,
            "ai_low_confidence_review_count": low_conf_msgs,
            "active_ai_model": active_model.version_tag if active_model else "shawn-nlu-v1.0.0",
            "active_ai_accuracy": active_model.accuracy_score if active_model else None,
        },
        "recent_transactions": [
            {
                "id": t.id,
                "transaction_reference": t.transaction_reference,
                "category": t.category,
                "amount": str(to_money(t.amount)),
                "platform_fee": str(to_money(t.platform_fee)),
                "currency": t.currency,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in tx_rows[:20]
        ],
    }


@router.get("/users")
def list_users(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    users = db.execute(select(User).order_by(User.created_at.desc()).limit(100)).scalars().all()
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "phone_number": u.phone_number,
                "role": u.role,
                "is_active": u.is_active,
                "mfa_enabled": u.mfa_enabled,
                "preferred_language": u.preferred_language,
            }
            for u in users
        ]
    }


@router.get("/institutions")
def list_institutions(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(select(Institution).order_by(Institution.created_at.desc())).scalars().all()
    return {
        "institutions": [
            {
                "id": i.id,
                "code": i.code,
                "name": i.name,
                "institution_type": i.institution_type,
                "onboarding_status": i.onboarding_status,
                "city": i.city,
                "is_sandbox": i.is_sandbox,
            }
            for i in rows
        ]
    }


@router.post("/institutions/onboard", status_code=201)
def submit_institution_onboarding(
    payload: InstitutionOnboardingRequest,
    current_user: User = Depends(require_roles(UserRole.HQ_SUPERADMIN.value, UserRole.HQ_ANALYST.value)),
    db: Session = Depends(get_db),
) -> dict:
    """Create a pending institution and open a Maker-Checker approval request."""
    inst = Institution(
        code=payload.code.upper(),
        name=payload.name,
        institution_type=payload.institution_type,
        onboarding_status=OnboardingStatus.PENDING_REVIEW.value,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        city=payload.city,
        registration_number=payload.registration_number,
    )
    db.add(inst)
    db.flush()

    mc = MakerCheckerRequest(
        action_type="approve_institution",
        resource_type="institution",
        resource_id=inst.id,
        payload_json=json.dumps({"code": inst.code, "name": inst.name, "type": inst.institution_type}),
        maker_user_id=current_user.id,
    )
    db.add(mc)
    db.commit()
    return {"institution_id": inst.id, "maker_checker_request_id": mc.id, "status": inst.onboarding_status}


@router.get("/maker-checker/requests")
def list_maker_checker_requests(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(select(MakerCheckerRequest).order_by(MakerCheckerRequest.created_at.desc())).scalars().all()
    return {
        "requests": [
            {
                "id": r.id,
                "action_type": r.action_type,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "payload": json.loads(r.payload_json),
                "maker_user_id": r.maker_user_id,
                "checker_user_id": r.checker_user_id,
                "status": r.status,
                "decision_notes": r.decision_notes,
            }
            for r in rows
        ]
    }


@router.post("/maker-checker/requests", status_code=201)
def create_maker_checker_request(
    payload: MakerCheckerCreateRequest,
    current_user: User = Depends(require_roles(UserRole.HQ_SUPERADMIN.value, UserRole.HQ_ANALYST.value)),
    db: Session = Depends(get_db),
) -> dict:
    mc = MakerCheckerRequest(
        action_type=payload.action_type,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        payload_json=json.dumps(payload.payload),
        maker_user_id=current_user.id,
    )
    db.add(mc)
    db.commit()
    return {"id": mc.id, "status": mc.status}


@router.post("/maker-checker/requests/{request_id}/decide")
def decide_maker_checker_request(
    request_id: str,
    payload: MakerCheckerDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.HQ_CHECKER.value, UserRole.HQ_SUPERADMIN.value)),
    db: Session = Depends(get_db),
) -> dict:
    """Enforce strict dual control: checker cannot be the same user as maker."""
    mc = db.get(MakerCheckerRequest, request_id)
    if not mc:
        raise HTTPException(status_code=404, detail="Maker-checker request not found.")
    if mc.status != "pending":
        raise HTTPException(status_code=409, detail="Request already decided.")
    if mc.maker_user_id == current_user.id:
        raise HTTPException(status_code=403, detail="Maker-checker violation: same administrator cannot both initiate and approve.")

    mc.checker_user_id = current_user.id
    mc.decision_notes = payload.notes
    mc.decided_at = datetime.now(timezone.utc)
    mc.status = "approved" if payload.approve else "rejected"

    if payload.approve:
        if mc.action_type == "approve_institution":
            inst = db.get(Institution, mc.resource_id)
            if inst:
                inst.onboarding_status = OnboardingStatus.ACTIVE.value
                db.add(
                    Biller(
                        institution_id=inst.id,
                        biller_code=f"BLR-{inst.code}",
                        display_name=inst.name,
                        category=inst.institution_type if inst.institution_type != "municipality" else "council_rates",
                    )
                )
        elif mc.action_type == "suspend_institution":
            inst = db.get(Institution, mc.resource_id)
            if inst:
                inst.onboarding_status = OnboardingStatus.SUSPENDED.value

    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action=f"maker_checker.{mc.status}",
            resource_type=mc.resource_type,
            resource_id=mc.resource_id,
            details_json=json.dumps({"request_id": mc.id, "action_type": mc.action_type}),
        )
    )
    db.commit()
    return {"id": mc.id, "status": mc.status}


@router.get("/fraud-alerts")
def list_fraud_alerts(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    alerts = db.execute(select(FraudAlert).order_by(FraudAlert.created_at.desc()).limit(50)).scalars().all()
    return {
        "alerts": [
            {
                "id": a.id,
                "alert_type": a.alert_type,
                "severity": a.severity,
                "risk_score": a.risk_score,
                "reason": a.reason,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ]
    }


@router.get("/ai/review-queue")
def list_ai_human_review_queue(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    msgs = db.execute(
        select(ConversationMessage)
        .where(ConversationMessage.needs_human_review.is_(True))
        .order_by(ConversationMessage.created_at.desc())
        .limit(50)
    ).scalars().all()
    return {
        "items": [
            {
                "id": m.id,
                "content": m.content,
                "language": m.language,
                "detected_intent": m.detected_intent,
                "confidence": m.confidence,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ]
    }


@router.get("/ai/models")
def list_ai_models(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    versions = db.execute(select(AIModelVersion).order_by(AIModelVersion.created_at.desc())).scalars().all()
    return {
        "model_versions": [
            {
                "id": v.id,
                "version_tag": v.version_tag,
                "dataset_version": v.dataset_version,
                "accuracy_score": v.accuracy_score,
                "macro_f1_score": v.macro_f1_score,
                "confidence_threshold": v.confidence_threshold,
                "is_production": v.is_production,
            }
            for v in versions
        ]
    }


@router.post("/fees")
def upsert_platform_fee(
    payload: FeeRuleUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.HQ_SUPERADMIN.value)),
    db: Session = Depends(get_db),
) -> dict:
    rule = db.execute(
        select(PlatformFee).where(
            PlatformFee.institution_type == payload.institution_type,
            PlatformFee.currency == payload.currency,
        )
    ).scalar_one_or_none()
    if rule:
        rule.percentage_rate = payload.percentage_rate
        rule.flat_fee = payload.flat_fee
        rule.min_fee = payload.min_fee
        rule.max_fee = payload.max_fee
    else:
        rule = PlatformFee(**payload.model_dump(), is_active=True)
        db.add(rule)
    db.commit()
    return {"status": "fee_rule_saved", "institution_type": payload.institution_type, "currency": payload.currency}


@router.post("/transactions/{transaction_id}/refund")
def admin_request_refund(
    transaction_id: str,
    payload: RefundRequestBody,
    current_user: User = Depends(require_roles(UserRole.HQ_SUPERADMIN.value, UserRole.HQ_ANALYST.value)),
    db: Session = Depends(get_db),
) -> dict:
    try:
        refund = request_refund(db, actor=current_user, transaction_id=transaction_id, reason=payload.reason)
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"refund_id": refund.id, "refund_reference": refund.refund_reference, "status": refund.status}


@router.post("/refunds/{refund_id}/approve")
def admin_approve_refund(
    refund_id: str,
    current_user: User = Depends(require_roles(UserRole.HQ_CHECKER.value, UserRole.HQ_SUPERADMIN.value)),
    db: Session = Depends(get_db),
) -> dict:
    try:
        refund = approve_and_execute_refund(db, checker=current_user, refund_id=refund_id)
    except PaymentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"refund_id": refund.id, "status": refund.status}


@router.get("/audit-logs")
def list_audit_logs(
    current_user: User = Depends(require_roles(*HQ_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    logs = db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).scalars().all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor_user_id": l.actor_user_id,
                "actor_role": l.actor_role,
                "action": l.action,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "outcome": l.outcome,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ]
    }
