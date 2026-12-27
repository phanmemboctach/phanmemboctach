"""
Secure Server-Side Super Admin Bootstrap Utility.
Enforces SINGLE SUPER_ADMIN owner policy and supports two zero-hardcode password paths:
  1. One-time expiring setup link sent to ADMIN_EMAIL (`/admin-setup?token=...`) where the owner
     sets their own password and enrolls MFA TOTP directly (default when no password is provided).
  2. Runtime environment variable `ADMIN_INITIAL_PASSWORD` (never hardcoded in source code).
"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import os
import sys
from typing import Optional

from .config import Settings
from .email_service import EmailService
from .models import EmailVerification, Role, User, UserRole, init_db, utcnow
from .security import (
    build_otpauth_uri,
    decrypt_secret,
    encrypt_secret,
    generate_secure_token,
    generate_totp_secret,
    hash_password,
    sha256_token,
    validate_email,
    validate_password_strength,
    write_audit_log,
)

UNSET_PASSWORD_MARKER = "UNSET_PASSWORD_REQUIRES_SETUP"


def bootstrap_super_admin(
    settings: Settings,
    email: str,
    password: Optional[str] = None,
    full_name: str = "Chủ sở hữu hệ thống (Super Admin)",
    enable_mfa: bool = True,
    setup_link_ttl_hours: int = 24,
) -> dict:
    email_clean = validate_email(email)
    if password is not None:
        validate_password_strength(password)
    _engine, SessionLocal = init_db(settings.database_url)

    setup_token: Optional[str] = None
    setup_url: Optional[str] = None

    with SessionLocal() as db:
        role_sa = db.query(Role).filter_by(code="SUPER_ADMIN").first()
        if not role_sa:
            raise RuntimeError("Role SUPER_ADMIN chưa được khởi tạo.")

        # Enforce SINGLE Super Admin owner policy: reject creating a second Super Admin with a different email
        existing_sas = (
            db.query(User)
            .join(UserRole, UserRole.user_id == User.id)
            .filter(UserRole.role_id == role_sa.id)
            .all()
        )
        other_sas = [u for u in existing_sas if u.email.lower() != email_clean]
        if other_sas:
            raise RuntimeError(
                f"Hệ thống chỉ cho phép duy nhất 1 tài khoản Super Admin (hiện đã tồn tại: {other_sas[0].email})."
            )

        user = db.query(User).filter_by(email=email_clean).first()
        totp_secret = generate_totp_secret()
        pw_hash = hash_password(password) if password is not None else UNSET_PASSWORD_MARKER

        if user is None:
            user = User(
                full_name=full_name.strip() or "Super Admin",
                email=email_clean,
                password_hash=pw_hash,
                organization="QS BRIDGE & ROAD AUTOMATION",
                status="ACTIVE",
                email_verified_at=utcnow(),
                approved_at=utcnow(),
                mfa_enabled=bool(enable_mfa),
                mfa_secret_enc=encrypt_secret(settings.secret_key, totp_secret),
                max_devices=10,
            )
            db.add(user)
            db.flush()
            created = True
        else:
            user.full_name = full_name.strip() or user.full_name
            if password is not None:
                user.password_hash = pw_hash
            user.status = "ACTIVE"
            user.email_verified_at = user.email_verified_at or utcnow()
            user.approved_at = user.approved_at or utcnow()
            user.mfa_enabled = bool(enable_mfa)
            if not user.mfa_secret_enc:
                user.mfa_secret_enc = encrypt_secret(settings.secret_key, totp_secret)
            else:
                totp_secret = decrypt_secret(settings.secret_key, user.mfa_secret_enc)
            created = False

        # Ensure ONLY SUPER_ADMIN role is assigned to the owner
        if not db.query(UserRole).filter_by(user_id=user.id, role_id=role_sa.id).first():
            db.query(UserRole).filter_by(user_id=user.id).delete()
            db.add(UserRole(user_id=user.id, role_id=role_sa.id, assigned_by="SERVER_BOOTSTRAP"))

        # If password is not set via env/CLI, issue a one-time expiring setup link for the owner
        password_mode = "ENV_OR_CLI" if password is not None else "ONE_TIME_SETUP_LINK"
        if password is None:
            # Invalidate any previous unused setup links
            db.query(EmailVerification).filter_by(
                user_id=user.id, purpose="ADMIN_INITIAL_SETUP", used_at=None
            ).update({"used_at": utcnow()})
            setup_token = generate_secure_token(36)
            db.add(
                EmailVerification(
                    user_id=user.id,
                    token_hash=sha256_token(setup_token),
                    purpose="ADMIN_INITIAL_SETUP",
                    expires_at=utcnow() + datetime.timedelta(hours=setup_link_ttl_hours),
                )
            )
            setup_url = f"{settings.public_base_url}/admin-setup?token={setup_token}"

        write_audit_log(
            db,
            action="SUPER_ADMIN_BOOTSTRAP",
            actor_user_id=user.id,
            actor_email=email_clean,
            target_type="user",
            target_id=user.id,
            result="SUCCESS",
            details={
                "created": created,
                "status": user.status,
                "mfa_enabled": bool(enable_mfa),
                "password_mode": password_mode,
            },
        )
        db.commit()

        result = {
            "user_id": user.id,
            "email": email_clean,
            "status": user.status,
            "email_verified": user.email_verified_at is not None,
            "role": "SUPER_ADMIN",
            "created": created,
            "password_initialized": password is not None,
            "password_mode": password_mode,
            "mfa_enabled": bool(enable_mfa),
            "totp_secret": totp_secret,
            "otpauth_uri": build_otpauth_uri(email_clean, totp_secret),
            "setup_token": setup_token,
            "setup_url": setup_url,
        }

    if setup_url:
        email_svc = EmailService(settings)
        delivery = asyncio.run(
            email_svc.send_admin_initial_setup_email(
                to_email=email_clean,
                full_name=full_name,
                setup_url=setup_url,
                totp_secret=totp_secret,
            )
        )
        result["email_delivery"] = delivery

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Khởi tạo tài khoản Super Admin chủ sở hữu (không hardcode mật khẩu)"
    )
    parser.add_argument("--email", help="Email Gmail chính của Super Admin (hoặc đọc từ ADMIN_EMAIL)")
    parser.add_argument("--name", default="Chủ sở hữu hệ thống (Super Admin)", help="Họ và tên Super Admin")
    parser.add_argument(
        "--setup-link",
        action="store_true",
        help="Tạo liên kết thiết lập mật khẩu & MFA dùng một lần gửi đến email Admin (không đặt mật khẩu trước)",
    )
    args = parser.parse_args()

    settings = Settings()
    email = (args.email or settings.admin_email or "").strip()
    if not email:
        print("Lỗi: Vui lòng truyền --email hoặc đặt biến môi trường ADMIN_EMAIL.", file=sys.stderr)
        sys.exit(1)

    env_password = None if args.setup_link else (os.environ.get("ADMIN_INITIAL_PASSWORD") or "").strip() or None
    res = bootstrap_super_admin(
        settings,
        email=email,
        password=env_password,
        full_name=args.name,
        enable_mfa=True,
    )

    print("\n=== KHỞI TẠO SUPER ADMIN CHỦ SỞ HỮU THÀNH CÔNG ===")
    print(f"Email          : {res['email']}")
    print(f"Vai trò        : {res['role']} (Duy nhất 1 Super Admin)")
    print(f"Trạng thái     : {res['status']} · Email: VERIFIED · MFA: BẮT BUỘC")
    print(f"Chế độ mật khẩu: {res['password_mode']}")
    print(f"Mã TOTP MFA    : {res['totp_secret']}")
    if res.get("setup_url"):
        print(f"Link thiết lập 1 lần: {res['setup_url']}")
        print(f"Kênh gửi email      : {res.get('email_delivery', {}).get('mode', 'LOCAL_OUTBOX')}")


if __name__ == "__main__":
    main()
