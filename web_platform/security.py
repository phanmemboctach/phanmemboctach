"""
Core Security Services for QS BRIDGE & ROAD AUTOMATION Platform:
  - Argon2id password hashing + strength validation
  - RFC 6238 TOTP Multi-Factor Authentication (MFA) for Super Admin (encrypted at rest via Fernet)
  - JWT Access Token + Rotating Refresh Token with Reuse Detection
  - Short-lived HMAC-SHA256 Signed Download URL tokens (bound to user_id & file_id)
  - Sliding-window Rate Limiter (brute-force protection)
  - Immutable Audit Trail helper
  - Backend RBAC permission checks
"""
from __future__ import annotations

import base64
import collections
import datetime
import hashlib
import hmac
import json
import re
import secrets
import struct
import time
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from .config import Settings
from .models import AuditLog, Permission, Role, RolePermission, User, UserRole, utcnow

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def validate_email(email: str) -> str:
    e = (email or "").strip().lower()
    if not _EMAIL_RE.fullmatch(e) or len(e) > 250:
        raise ValueError("Địa chỉ email không hợp lệ.")
    return e


def validate_password_strength(password: str) -> None:
    p = password or ""
    if len(p) < 8:
        raise ValueError("Mật khẩu phải có tối thiểu 8 ký tự.")
    if not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p):
        raise ValueError("Mật khẩu phải chứa cả chữ cái và chữ số.")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def sha256_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


# -------------------------------------------------------------------------
# Fernet symmetric encryption for MFA TOTP secrets at rest
# -------------------------------------------------------------------------
def _fernet_for(secret_key: str) -> Fernet:
    key_bytes = hashlib.sha256(secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(key_bytes))


def encrypt_secret(secret_key: str, plain: str) -> str:
    return _fernet_for(secret_key).encrypt(plain.encode("utf-8")).decode("utf-8")


def decrypt_secret(secret_key: str, token: str) -> str:
    return _fernet_for(secret_key).decrypt(token.encode("utf-8")).decode("utf-8")


# -------------------------------------------------------------------------
# RFC 6238 TOTP MFA (Zero external dependencies, compatible with Google Authenticator / Authy)
# -------------------------------------------------------------------------
def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_code(secret_b32: str, for_time: Optional[int] = None, step: int = 30, digits: int = 6) -> str:
    ts = int(time.time() if for_time is None else for_time)
    counter = ts // step
    pad = "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode((secret_b32 + pad).upper())
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code_int).zfill(digits)


def verify_totp(secret_b32: str, user_code: str, window: int = 1) -> bool:
    code_clean = re.sub(r"\s+", "", str(user_code or ""))
    if not code_clean.isdigit() or len(code_clean) != 6:
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        if hmac.compare_digest(totp_code(secret_b32, now + delta * 30), code_clean):
            return True
    return False


def build_otpauth_uri(email: str, secret_b32: str, issuer: str = "QS Bridge & Road") -> str:
    from urllib.parse import quote
    return f"otpauth://totp/{quote(issuer)}:{quote(email)}?secret={secret_b32}&issuer={quote(issuer)}&digits=6&period=30"


# -------------------------------------------------------------------------
# JWT Access Tokens + HMAC-Signed Short-Lived Download URLs
# -------------------------------------------------------------------------
def create_access_token(settings: Settings, user_id: str, session_id: str, roles: List[str], mfa_verified: bool = False) -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": user_id,
        "sid": session_id,
        "roles": roles,
        "mfa": bool(mfa_verified),
        "iat": int(now.timestamp()),
        "exp": int((now + datetime.timedelta(minutes=settings.jwt_access_ttl_minutes)).timestamp()),
        "typ": "access",
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(settings: Settings, token: str) -> Optional[Dict[str, Any]]:
    try:
        data = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if data.get("typ") != "access":
            return None
        return data
    except Exception:
        return None


def create_trusted_admin_token(settings: Settings, user_id: str, ttl_days: int = 365) -> str:
    """Tạo cookie xác nhận trình duyệt/thiết bị Admin đã xác thực MFA, không hỏi lại MFA trên máy đã tin cậy."""
    exp = int(time.time()) + int(ttl_days) * 86400
    payload = {"u": user_id, "exp": exp, "typ": "trusted_admin"}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_trusted_admin_token(settings: Settings, token: Optional[str], expected_user_id: str) -> bool:
    if not token or "." not in token:
        return False
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(settings.secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return False
    try:
        data = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if data.get("typ") != "trusted_admin":
            return False
        if data.get("u") != expected_user_id:
            return False
        return int(data.get("exp", 0)) >= int(time.time())
    except Exception:
        return False


def create_signed_download_token(
    settings: Settings,
    user_id: str,
    release_id: str,
    file_id: str,
    source: str = "WEB",
    ttl_seconds: Optional[int] = None,
) -> str:
    exp = int(time.time()) + int(ttl_seconds or settings.signed_download_ttl_seconds)
    payload = {"u": user_id, "r": release_id, "f": file_id, "s": source, "exp": exp}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_signed_download_token(settings: Settings, token: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(settings.secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


# -------------------------------------------------------------------------
# Sliding-Window Rate Limiter
# -------------------------------------------------------------------------
class RateLimiter:
    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = collections.defaultdict(collections.deque)

    def check(self, key: str, max_hits: int, window_seconds: int) -> Tuple[bool, int]:
        now = time.monotonic()
        dq = self._buckets[key]
        cutoff = now - window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_hits:
            retry_after = max(1, int(dq[0] + window_seconds - now))
            return False, retry_after
        dq.append(now)
        return True, 0


# -------------------------------------------------------------------------
# RBAC Helpers & Audit Trail Writer
# -------------------------------------------------------------------------
def get_user_roles_and_permissions(db: Session, user_id: str) -> Tuple[List[str], Set[str]]:
    rows = (
        db.query(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .filter(UserRole.user_id == user_id)
        .all()
    )
    role_codes = [r[0] for r in rows]
    if not role_codes:
        role_codes = ["USER"]
    perm_rows = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .filter(Role.code.in_(role_codes))
        .all()
    )
    return role_codes, {p[0] for p in perm_rows}


ACTIVE_USER_STATUSES = ("ACTIVE", "APPROVED")


def is_user_active(status: Optional[str]) -> bool:
    return str(status or "").upper() in ACTIVE_USER_STATUSES


def count_super_admins(db: Session) -> int:
    return (
        db.query(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .join(User, User.id == UserRole.user_id)
        .filter(Role.code == "SUPER_ADMIN", User.status.in_(ACTIVE_USER_STATUSES))
        .count()
    )


def write_audit_log(
    db: Session,
    action: str,
    actor_user_id: Optional[str] = None,
    actor_email: Optional[str] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    result: str = "SUCCESS",
    ip_address: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    log = AuditLog(
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        result=result,
        ip_address=ip_address,
        details_json=json.dumps(details or {}, ensure_ascii=False),
        created_at=utcnow(),
    )
    db.add(log)
