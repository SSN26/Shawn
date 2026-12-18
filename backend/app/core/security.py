"""Security primitives: hashing, JWT, TOTP MFA, Fernet encryption, HMAC webhooks."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from cryptography.fernet import Fernet

from app.core.config import get_settings


def _derive_fernet_key(raw_secret: str) -> bytes:
    digest = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> Fernet:
    """Return Fernet cipher for encrypting institutional credentials and secrets at rest."""
    settings = get_settings()
    if settings.credentials_encryption_key:
        key = settings.credentials_encryption_key.encode("utf-8")
    else:
        key = _derive_fernet_key(settings.jwt_secret_key)
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a sensitive string before persisting at rest."""
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a persisted secret string."""
    return get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def hash_secret(value: str, *, salt: str | None = None) -> str:
    """Hash passwords or payment PINs using salted scrypt (never stored in plaintext)."""
    actual_salt = salt or secrets.token_hex(16)
    derived = hashlib.scrypt(
        value.encode("utf-8"),
        salt=actual_salt.encode("utf-8"),
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${actual_salt}${base64.b64encode(derived).decode('ascii')}"


def verify_secret(value: str, stored_hash: str) -> bool:
    """Constant-time verification of a password or PIN against a stored scrypt hash."""
    try:
        scheme, salt, expected_b64 = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    derived = hashlib.scrypt(
        value.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    candidate_b64 = base64.b64encode(derived).decode("ascii")
    return hmac.compare_digest(candidate_b64, expected_b64)


def generate_totp_secret() -> str:
    """Generate a base32 TOTP secret for MFA enrollment."""
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def compute_totp(secret_b32: str, *, for_time: int | None = None, step: int = 30) -> str:
    """Compute RFC 6238 6-digit TOTP code without external dependencies."""
    padded = secret_b32.upper() + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((for_time if for_time is not None else time.time()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{code_int % 1_000_000:06d}"


def verify_totp(secret_b32: str, code: str, *, window: int = 1) -> bool:
    """Verify a 6-digit TOTP code within +/- window time steps."""
    cleaned = code.strip()
    if len(cleaned) != 6 or not cleaned.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        expected = compute_totp(secret_b32, for_time=now + delta * 30)
        if hmac.compare_digest(cleaned, expected):
            return True
    return False


def create_access_token(
    subject: str,
    role: str,
    *,
    extra_claims: dict[str, Any] | None = None,
    expires_minutes: int | None = None,
) -> str:
    """Issue signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": secrets.token_hex(12),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str, role: str) -> str:
    """Issue signed JWT refresh token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {
        "sub": subject,
        "role": role,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token."""
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def sign_webhook_payload(payload_bytes: bytes, secret: str | None = None) -> str:
    """Generate HMAC-SHA256 signature for webhook authentication."""
    key = (secret or get_settings().webhook_hmac_secret).encode("utf-8")
    return hmac.new(key, payload_bytes, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    payload_bytes: bytes, signature: str, secret: str | None = None
) -> bool:
    """Verify HMAC-SHA256 webhook signature in constant time."""
    expected = sign_webhook_payload(payload_bytes, secret=secret)
    provided = signature.replace("sha256=", "").strip()
    return hmac.compare_digest(expected, provided)
