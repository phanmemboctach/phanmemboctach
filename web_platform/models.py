"""
Relational Database Schema (17 core tables + role_permissions join) for
QS BRIDGE & ROAD AUTOMATION Ecosystem using SQLAlchemy 2.0 ORM.
Compatible with SQLite (development/testing) and PostgreSQL (production).
"""
from __future__ import annotations

import datetime
import json
import uuid
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


# 1. users
class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    full_name = Column(String(160), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    organization = Column(String(200), nullable=True, default="")
    phone = Column(String(40), nullable=True, default="")
    # PENDING_EMAIL | PENDING_APPROVAL | APPROVED | REJECTED | SUSPENDED | REVOKED
    status = Column(String(32), nullable=False, default="PENDING_EMAIL", index=True)
    rejection_reason = Column(Text, nullable=True)
    email_verified_at = Column(DateTime, nullable=True)
    approved_by = Column(String(36), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    mfa_enabled = Column(Boolean, nullable=False, default=False)
    mfa_secret_enc = Column(Text, nullable=True)
    max_devices = Column(Integer, nullable=False, default=2)
    current_app_version = Column(String(40), nullable=True)
    last_active_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    roles = relationship("UserRole", back_populates="user", cascade="all, delete-orphan")
    devices = relationship("Device", back_populates="user", cascade="all, delete-orphan")


# 2. roles
class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(40), nullable=False, unique=True, index=True)  # SUPER_ADMIN, ADMIN, SUPPORT, USER
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)

    permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")


# 3. permissions
class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(80), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_perm"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)

    role = relationship("Role", back_populates="permissions")
    permission = relationship("Permission")


# 4. user_roles
class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by = Column(String(36), nullable=True)
    assigned_at = Column(DateTime, nullable=False, default=utcnow)

    user = relationship("User", back_populates="roles")
    role = relationship("Role")


# 5. email_verifications
class EmailVerification(Base):
    __tablename__ = "email_verifications"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), nullable=False, unique=True, index=True)
    purpose = Column(String(32), nullable=False, default="VERIFY_EMAIL")  # VERIFY_EMAIL | RESET_PASSWORD
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


# 6. sessions (Refresh Token Rotation + Family Revocation)
class UserSession(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    family_id = Column(String(36), nullable=False, index=True)
    refresh_token_hash = Column(String(128), nullable=False, unique=True, index=True)
    device_uid = Column(String(128), nullable=True, index=True)
    client_type = Column(String(24), nullable=False, default="WEB")  # WEB | DESKTOP
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    mfa_verified = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    last_used_at = Column(DateTime, nullable=False, default=utcnow)
    created_at = Column(DateTime, nullable=False, default=utcnow)


# 7. devices
class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (UniqueConstraint("user_id", "device_uid", name="uq_user_device"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_uid = Column(String(128), nullable=False, index=True)
    device_name = Column(String(160), nullable=False)
    os_info = Column(String(160), nullable=True, default="")
    app_version = Column(String(40), nullable=True, default="")
    status = Column(String(24), nullable=False, default="ACTIVE", index=True)  # ACTIVE | LOCKED | REVOKED
    activated_at = Column(DateTime, nullable=False, default=utcnow)
    last_seen_at = Column(DateTime, nullable=False, default=utcnow)

    user = relationship("User", back_populates="devices")


# 8. software_products
class SoftwareProduct(Base):
    __tablename__ = "software_products"

    id = Column(String(36), primary_key=True, default=new_uuid)
    slug = Column(String(80), nullable=False, unique=True, index=True)
    name = Column(String(180), nullable=False)
    tagline = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


# 9. software_releases
class SoftwareRelease(Base):
    __tablename__ = "software_releases"
    __table_args__ = (UniqueConstraint("product_id", "version", name="uq_product_version"),)

    id = Column(String(36), primary_key=True, default=new_uuid)
    product_id = Column(String(36), ForeignKey("software_products.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(String(40), nullable=False, index=True)
    build_number = Column(String(64), nullable=False, default="")
    channel = Column(String(24), nullable=False, default="STABLE")  # STABLE | BETA
    # DRAFT | TESTING | PUBLISHED | DEPRECATED | ROLLED_BACK
    status = Column(String(24), nullable=False, default="DRAFT", index=True)
    is_latest = Column(Boolean, nullable=False, default=False, index=True)
    is_mandatory = Column(Boolean, nullable=False, default=False)
    min_supported_version = Column(String(40), nullable=True)
    os_support = Column(String(120), nullable=False, default="Windows 10 / 11 (64-bit)")
    system_requirements = Column(Text, nullable=True, default="Windows 10/11 64-bit, RAM >= 8GB, Ổ cứng trống >= 2GB")
    ci_status = Column(String(32), nullable=False, default="MANUAL")  # PASSED | FAILED | RUNNING | MANUAL
    test_summary = Column(Text, nullable=True, default="")
    built_at = Column(DateTime, nullable=False, default=utcnow)
    published_at = Column(DateTime, nullable=True)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    files = relationship("ReleaseFile", back_populates="release", cascade="all, delete-orphan")
    notes = relationship("ReleaseNote", back_populates="release", uselist=False, cascade="all, delete-orphan")


# 10. release_files
class ReleaseFile(Base):
    __tablename__ = "release_files"

    id = Column(String(36), primary_key=True, default=new_uuid)
    release_id = Column(String(36), ForeignKey("software_releases.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    storage_key = Column(String(512), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False, default=0)
    sha256_hex = Column(String(64), nullable=False)
    signature_info = Column(String(255), nullable=True, default="Chưa cấu hình chứng thư ký số")
    is_signed = Column(Boolean, nullable=False, default=False)
    file_type = Column(String(32), nullable=False, default="PORTABLE_ZIP")  # INSTALLER | PORTABLE_ZIP | UPDATER_PATCH
    uploaded_at = Column(DateTime, nullable=False, default=utcnow)

    release = relationship("SoftwareRelease", back_populates="files")


# 11. release_notes
class ReleaseNote(Base):
    __tablename__ = "release_notes"

    id = Column(String(36), primary_key=True, default=new_uuid)
    release_id = Column(String(36), ForeignKey("software_releases.id", ondelete="CASCADE"), nullable=False, unique=True)
    new_features = Column(Text, nullable=False, default="")
    improvements = Column(Text, nullable=False, default="")
    bug_fixes = Column(Text, nullable=False, default="")
    known_issues = Column(Text, nullable=False, default="")
    upgrade_requirements = Column(Text, nullable=False, default="Tự động giữ nguyên dữ liệu dự án cục bộ.")
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    release = relationship("SoftwareRelease", back_populates="notes")


# 12. download_logs
class DownloadLog(Base):
    __tablename__ = "download_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    release_id = Column(String(36), ForeignKey("software_releases.id", ondelete="SET NULL"), nullable=True, index=True)
    release_file_id = Column(String(36), ForeignKey("release_files.id", ondelete="SET NULL"), nullable=True)
    source = Column(String(24), nullable=False, default="WEB")  # WEB | DESKTOP_UPDATER
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    downloaded_at = Column(DateTime, nullable=False, default=utcnow, index=True)


# 13. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=new_uuid)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    # NEW_VERSION | MANDATORY_UPDATE | MAINTENANCE | IMPORTANT | SECURITY | DEPRECATION
    notif_type = Column(String(32), nullable=False, default="IMPORTANT")
    priority = Column(String(16), nullable=False, default="NORMAL")  # LOW | NORMAL | HIGH | CRITICAL
    # ALL | APPROVED | BY_VERSION | BY_STATUS
    target_scope = Column(String(32), nullable=False, default="APPROVED")
    target_filter = Column(String(120), nullable=True, default="")
    channels = Column(String(64), nullable=False, default="WEB,DESKTOP,EMAIL")
    send_status = Column(String(32), nullable=False, default="SENT")
    sent_count = Column(Integer, nullable=False, default=0)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)


# 14. notification_receipts
class NotificationReceipt(Base):
    __tablename__ = "notification_receipts"
    __table_args__ = (UniqueConstraint("notification_id", "user_id", name="uq_notif_user"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    notification_id = Column(String(36), ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email_status = Column(String(24), nullable=False, default="PENDING")  # PENDING | SENT | FAILED | SKIPPED
    email_sent_at = Column(DateTime, nullable=True)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


# 15. audit_logs (immutable append-only security log)
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_user_id = Column(String(36), nullable=True, index=True)
    actor_email = Column(String(255), nullable=True)
    action = Column(String(80), nullable=False, index=True)
    target_type = Column(String(64), nullable=True)
    target_id = Column(String(128), nullable=True)
    result = Column(String(24), nullable=False, default="SUCCESS")  # SUCCESS | DENIED | FAILED
    ip_address = Column(String(64), nullable=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)


# 16. support_tickets
class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    requester_name = Column(String(160), nullable=False)
    requester_email = Column(String(255), nullable=False)
    category = Column(String(64), nullable=False, default="TECHNICAL")  # INSTALL | ACCOUNT | UPDATE | TECHNICAL | LICENSE
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="OPEN", index=True)  # OPEN | IN_PROGRESS | RESOLVED | CLOSED
    admin_reply = Column(Text, nullable=True)
    replied_by = Column(String(36), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


# 18. update_requests (Admin-approved seamless in-place desktop updates)
class UpdateRequest(Base):
    __tablename__ = "update_requests"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    release_id = Column(String(36), ForeignKey("software_releases.id", ondelete="CASCADE"), nullable=False, index=True)
    device_uid = Column(String(120), nullable=False, default="")
    device_name = Column(String(150), nullable=False, default="Windows PC")
    from_version = Column(String(40), nullable=False, default="")
    to_version = Column(String(40), nullable=False, default="")
    # PENDING | APPROVED | REJECTED | COMPLETED
    status = Column(String(24), nullable=False, default="PENDING", index=True)
    decided_by = Column(String(255), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


# 17. system_settings
class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value_json = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    updated_by = Column(String(36), nullable=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


Index("ix_audit_action_created", AuditLog.action, AuditLog.created_at)
Index("ix_releases_status_latest", SoftwareRelease.status, SoftwareRelease.is_latest)


ROLE_PERMISSIONS_SEED = {
    "SUPER_ADMIN": [
        "users.view", "users.approve", "users.lock", "users.revoke",
        "roles.manage", "devices.manage",
        "releases.view", "releases.upload", "releases.publish", "releases.rollback",
        "notifications.send", "email.manage", "autoupdate.manage",
        "audit.view", "tickets.manage", "settings.manage",
        "software.download",
    ],
    "ADMIN": [
        "users.view", "users.approve", "users.lock", "devices.manage",
        "releases.view", "releases.upload", "notifications.send",
        "audit.view", "tickets.manage", "software.download",
    ],
    "SUPPORT": [
        "users.view", "tickets.manage", "releases.view", "software.download",
    ],
    "USER": [
        "software.download",
    ],
}

ROLE_DESCRIPTIONS = {
    "SUPER_ADMIN": ("Super Admin (Chủ sở hữu)", "Toàn quyền quản trị hệ thống, phân quyền Admin phụ, phát hành & thu hồi phiên bản, cấu hình bảo mật."),
    "ADMIN": ("Quản trị viên (Admin)", "Phê duyệt tài khoản người dùng, quản lý thiết bị, tải lên bộ cài thử nghiệm và gửi thông báo."),
    "SUPPORT": ("Hỗ trợ kỹ thuật (Support)", "Tiếp nhận, phản hồi yêu cầu hỗ trợ kỹ thuật và tra cứu trạng thái người dùng."),
    "USER": ("Kỹ sư / Người dùng", "Tải bộ cài đặt, kích hoạt và sử dụng phần mềm QS Bridge & Road Automation."),
}


def normalize_database_url(database_url: str) -> str:
    url = (database_url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def build_engine(database_url: str):
    database_url = normalize_database_url(database_url)
    if database_url.startswith("sqlite:///"):
        db_file = database_url.replace("sqlite:///", "", 1)
        from pathlib import Path
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(database_url, connect_args={"check_same_thread": False}, future=True)

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.close()

        return eng
    return create_engine(database_url, pool_size=5, max_overflow=10, pool_recycle=240, future=True)


def init_db(database_url: str):
    from .migrations import run_migrations
    run_migrations(database_url)
    engine = build_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    with SessionLocal() as db:
        seed_core_metadata(db)
    return engine, SessionLocal


def seed_core_metadata(db: Session) -> None:
    # Seed Permissions
    all_perms = sorted({p for plist in ROLE_PERMISSIONS_SEED.values() for p in plist})
    perm_map = {}
    for pcode in all_perms:
        p = db.query(Permission).filter_by(code=pcode).first()
        if not p:
            p = Permission(code=pcode, description=pcode)
            db.add(p)
            db.flush()
        perm_map[pcode] = p

    # Seed Roles & RolePermissions
    for rcode, plist in ROLE_PERMISSIONS_SEED.items():
        r = db.query(Role).filter_by(code=rcode).first()
        rname, rdesc = ROLE_DESCRIPTIONS[rcode]
        if not r:
            r = Role(code=rcode, name=rname, description=rdesc)
            db.add(r)
            db.flush()
        for pcode in plist:
            pid = perm_map[pcode].id
            if not db.query(RolePermission).filter_by(role_id=r.id, permission_id=pid).first():
                db.add(RolePermission(role_id=r.id, permission_id=pid))

    # Seed primary SoftwareProduct
    prod = db.query(SoftwareProduct).filter_by(slug="qs-bridge-road-automation").first()
    if not prod:
        prod = SoftwareProduct(
            slug="qs-bridge-road-automation",
            name="QS BRIDGE & ROAD AUTOMATION",
            tagline="PROFESSIONAL QUANTITY SURVEYING & CONSTRUCTION COST ENGINEERING SOFTWARE",
            description="Hệ thống tự động hóa bóc tách khối lượng Cầu Đường, BIM 3D, Dự toán Thông tư 36/37/38/2026 và Tiến độ thi công 4D.",
        )
        db.add(prod)

    # Seed default system settings
    default_settings = {
        "default_max_devices": (2, "Số thiết bị tối đa mặc định trên mỗi tài khoản người dùng"),
        "require_admin_approval": (True, "Bắt buộc Admin phê duyệt sau khi xác thực email"),
        "offline_grace_days": (7, "Số ngày cho phép sử dụng ngoại tuyến trên Desktop khi mất Internet"),
        "auto_publish_ci": (False, "Tự động chuyển sang Published khi CI pass (mặc định tắt — cần Admin duyệt)"),
        "maintenance_mode": (False, "Bật chế độ bảo trì hệ thống"),
    }
    for k, (val, desc) in default_settings.items():
        if not db.query(SystemSetting).filter_by(key=k).first():
            db.add(SystemSetting(key=k, value_json=json.dumps(val), description=desc))

    db.commit()
