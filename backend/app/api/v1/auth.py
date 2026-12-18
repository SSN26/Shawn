"""Authentication, MFA, PIN management, device management, consent, and recovery APIs."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit, get_current_user
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    generate_totp_secret,
    hash_secret,
    verify_secret,
    verify_totp,
)
from app.models.common import UserRole
from app.models.security import AuditLog
from app.models.users import Guardian, User, UserDevice, UserProfile
from app.schemas.all import (
    ConsentUpdateRequest,
    LoginRequest,
    MFAVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    SetPinRequest,
    TokenResponse,
)


router = APIRouter(prefix="/auth", tags=["Authentication & Security"], dependencies=[Depends(enforce_rate_limit)])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "phone_number": user.phone_number,
        "role": user.role,
        "preferred_language": user.preferred_language,
        "mfa_enabled": user.mfa_enabled,
        "kyc_status": user.kyc_status,
        "consent_ai_training": user.consent_ai_training,
        "first_name": user.profile.first_name if user.profile else "",
        "last_name": user.profile.last_name if user.profile else "",
    }


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    exists = db.execute(
        select(User).where((User.email == payload.email.lower()) | (User.phone_number == payload.phone_number))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Email or phone number is already registered.")

    user = User(
        email=payload.email.lower(),
        phone_number=payload.phone_number,
        password_hash=hash_secret(payload.password),
        pin_hash=hash_secret(payload.pin),
        role=UserRole.CITIZEN.value,
        is_verified=True,
        kyc_status="basic_verified",
        preferred_language=payload.preferred_language,
        consent_ai_training=payload.consent_ai_training,
    )
    db.add(user)
    db.flush()

    db.add(
        UserProfile(
            user_id=user.id,
            first_name=payload.first_name,
            last_name=payload.last_name,
        )
    )
    db.add(
        Guardian(
            user_id=user.id,
            full_name=f"{payload.first_name} {payload.last_name}",
            primary_phone=payload.phone_number,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_role=user.role,
            action="auth.register",
            resource_type="user",
            resource_id=user.id,
        )
    )
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
        user=_serialize_user(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if not user or not verify_secret(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended.")

    now = datetime.now(timezone.utc)
    user.last_login_at = now
    if payload.device_fingerprint:
        dev = db.execute(
            select(UserDevice).where(
                UserDevice.user_id == user.id,
                UserDevice.device_fingerprint == payload.device_fingerprint,
            )
        ).scalar_one_or_none()
        if dev:
            dev.last_seen_at = now
        else:
            db.add(
                UserDevice(
                    user_id=user.id,
                    device_fingerprint=payload.device_fingerprint,
                    device_name=payload.device_name or "Shawn Client",
                    platform=payload.platform,
                    last_seen_at=now,
                )
            )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_role=user.role,
            action="auth.login",
            resource_type="user",
            resource_id=user.id,
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    db.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
        user=_serialize_user(user),
    )


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> dict:
    try:
        decoded = decode_token(payload.refresh_token)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Token is not a refresh token.")
    user = db.get(User, decoded.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User unavailable.")
    return {
        "access_token": create_access_token(user.id, user.role),
        "refresh_token": create_refresh_token(user.id, user.role),
        "token_type": "bearer",
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    devices = db.execute(select(UserDevice).where(UserDevice.user_id == current_user.id)).scalars().all()
    data = _serialize_user(current_user)
    data["devices"] = [
        {"id": d.id, "device_name": d.device_name, "platform": d.platform, "is_trusted": d.is_trusted}
        for d in devices
    ]
    return data


@router.post("/pin")
def update_payment_pin(
    payload: SetPinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_secret(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    current_user.pin_hash = hash_secret(payload.new_pin)
    current_user.pin_failed_attempts = 0
    current_user.pin_locked_until = None
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="auth.pin_updated",
            resource_type="user",
            resource_id=current_user.id,
        )
    )
    db.commit()
    return {"status": "pin_updated"}


@router.post("/mfa/enroll")
def enroll_mfa(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    secret = generate_totp_secret()
    current_user.mfa_secret_encrypted = encrypt_secret(secret)
    db.commit()
    return {
        "totp_secret": secret,
        "provisioning_uri": f"otpauth://totp/Shawn:{current_user.email}?secret={secret}&issuer=ShawnPayments",
        "message": "Verify a 6-digit code via /auth/mfa/verify to activate MFA.",
    }


@router.post("/mfa/verify")
def verify_mfa(
    payload: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not current_user.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="MFA enrollment has not been initiated.")
    secret = decrypt_secret(current_user.mfa_secret_encrypted)
    if not verify_totp(secret, payload.code):
        raise HTTPException(status_code=401, detail="Invalid 6-digit MFA code.")
    current_user.mfa_enabled = True
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="auth.mfa_enabled",
            resource_type="user",
            resource_id=current_user.id,
        )
    )
    db.commit()
    return {"mfa_enabled": True}


@router.put("/consent")
def update_consent(
    payload: ConsentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    current_user.consent_ai_training = payload.consent_ai_training
    if payload.consent_marketing is not None:
        current_user.consent_marketing = payload.consent_marketing
    if payload.preferred_language in ("en", "sn", "nd"):
        current_user.preferred_language = payload.preferred_language
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="auth.consent_updated",
            resource_type="user",
            resource_id=current_user.id,
            details_json=json.dumps({"consent_ai_training": payload.consent_ai_training}),
        )
    )
    db.commit()
    return _serialize_user(current_user)
