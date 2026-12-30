"""
Environment-driven configuration for QS Bridge & Road Automation Platform.
Never hardcodes production secrets, SMTP passwords, or database credentials.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv_if_present(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv_if_present(BASE_DIR / ".env")


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.environ.get("QS_PLATFORM_ENV", "development"))
    host: str = field(default_factory=lambda: os.environ.get("QS_PLATFORM_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(os.environ.get("PORT") or os.environ.get("QS_PLATFORM_PORT") or "8080"))
    public_base_url: str = field(
        default_factory=lambda: (
            os.environ.get("PUBLIC_BASE_URL")
            or os.environ.get("RENDER_EXTERNAL_URL")
            or "http://127.0.0.1:8080"
        ).rstrip("/")
    )

    # Database: SQLite for local dev/test, PostgreSQL (postgresql+psycopg2://...) for production
    database_url: str = field(
        default_factory=lambda: (
            os.environ.get("DATABASE_URL")
            or os.environ.get("QS_DATABASE_URL")
            or f"sqlite:///{(BASE_DIR / 'runtime' / 'qs_platform.sqlite').as_posix()}"
        )
    )

    # Secrets (MUST be set via environment variable in production)
    secret_key: str = field(default_factory=lambda: os.environ.get("SECRET_KEY") or _load_or_create_dev_secret())
    ci_api_token: str = field(default_factory=lambda: os.environ.get("CI_API_TOKEN", ""))

    # Token & Security policies
    jwt_access_ttl_minutes: int = field(default_factory=lambda: int(os.environ.get("JWT_ACCESS_TTL_MIN", "720")))
    jwt_refresh_ttl_days: int = field(default_factory=lambda: int(os.environ.get("JWT_REFRESH_TTL_DAYS", "90")))
    email_verify_ttl_hours: int = field(default_factory=lambda: int(os.environ.get("EMAIL_VERIFY_TTL_HOURS", "24")))
    password_reset_ttl_minutes: int = field(default_factory=lambda: int(os.environ.get("PASSWORD_RESET_TTL_MIN", "60")))
    signed_download_ttl_seconds: int = field(default_factory=lambda: int(os.environ.get("SIGNED_DOWNLOAD_TTL_SEC", "7200")))
    default_max_devices: int = field(default_factory=lambda: int(os.environ.get("DEFAULT_MAX_DEVICES", "2")))
    cookie_secure: bool = field(default_factory=lambda: _env_bool("COOKIE_SECURE", False))

    # Super Admin bootstrap email (set in .env, never hardcoded in frontend)
    admin_email: str = field(default_factory=lambda: os.environ.get("ADMIN_EMAIL", "").strip().lower())
    admin_full_name: str = field(default_factory=lambda: os.environ.get("ADMIN_FULL_NAME", "Quản trị viên Hệ thống"))

    # Private storage directory (outside /static, never directly web-accessible)
    private_storage_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("PRIVATE_STORAGE_DIR", str(BASE_DIR / "runtime" / "private_storage")))
    )
    email_outbox_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("EMAIL_OUTBOX_DIR", str(BASE_DIR / "runtime" / "email_outbox")))
    )
    backup_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("BACKUP_DIR", str(BASE_DIR / "runtime" / "backups")))
    )

    # SMTP Email configuration (provided via environment / secret manager)
    smtp_host: str = field(default_factory=lambda: os.environ.get("SMTP_HOST", "").strip())
    smtp_port: int = field(default_factory=lambda: int(os.environ.get("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.environ.get("SMTP_USER", "").strip())
    smtp_password: str = field(default_factory=lambda: os.environ.get("SMTP_PASSWORD", ""))
    smtp_use_tls: bool = field(default_factory=lambda: _env_bool("SMTP_USE_TLS", True))
    smtp_from_email: str = field(default_factory=lambda: os.environ.get("SMTP_FROM_EMAIL", "noreply@qs-bridge-road.local"))
    smtp_from_name: str = field(default_factory=lambda: os.environ.get("SMTP_FROM_NAME", "QS BRIDGE & ROAD AUTOMATION"))
    # HTTPS Email APIs (for Cloud hosts like Render Free that block outbound SMTP port 587)
    brevo_api_key: str = field(default_factory=lambda: os.environ.get("BREVO_API_KEY", "").strip())
    email_webhook_url: str = field(default_factory=lambda: os.environ.get("EMAIL_WEBHOOK_URL", "").strip())
    email_webhook_secret: str = field(default_factory=lambda: os.environ.get("EMAIL_WEBHOOK_SECRET", "").strip())
    google_site_verification: str = field(default_factory=lambda: os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip())

    # Upload limits (default 2 GB for Windows installer / portable zip)
    max_upload_bytes: int = field(default_factory=lambda: int(os.environ.get("MAX_UPLOAD_BYTES", str(2 * 1024 * 1024 * 1024))))


def _load_or_create_dev_secret() -> str:
    sec_file = BASE_DIR / "runtime" / ".dev_secret_key"
    sec_file.parent.mkdir(parents=True, exist_ok=True)
    if sec_file.is_file():
        val = sec_file.read_text(encoding="utf-8").strip()
        if len(val) >= 32:
            return val
    val = secrets.token_urlsafe(48)
    sec_file.write_text(val, encoding="utf-8")
    return val
