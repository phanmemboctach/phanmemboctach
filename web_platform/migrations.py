"""
Versioned, Idempotent Database Migration Runner for QS BRIDGE & ROAD AUTOMATION Platform.
Tracks applied migrations in `schema_migrations` table. Compatible with SQLite and PostgreSQL.
"""
from __future__ import annotations

import logging
from typing import Callable, List, Tuple

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import Settings
from .models import Base, build_engine, utcnow

logger = logging.getLogger("qs_platform.migrations")


def _mig_001_initial_17_tables(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def _mig_002_super_admin_email_and_autoupdate_settings(engine: Engine) -> None:
    """Ensures schema_migrations, email/autoupdate permissions & settings columns are ready."""
    with engine.begin() as conn:
        # Ensure new settings exist idempotently (handled cleanly via ORM seed as well)
        defaults = [
            ("auto_update_enabled", "true", "Bật/tắt hệ thống kiểm tra cập nhật tự động trên Desktop"),
            ("auto_update_check_interval_hours", "12", "Chu kỳ kiểm tra cập nhật định kỳ trên Desktop (giờ)"),
            ("min_required_version", '""', "Phiên bản tối thiểu bắt buộc trên Desktop (rỗng = không ép buộc)"),
            ("single_super_admin_enforced", "true", "Chỉ cho phép duy nhất 1 tài khoản Super Admin chủ sở hữu"),
        ]
        now_str = utcnow().strftime("%Y-%m-%d %H:%M:%S")
        for k, vj, desc in defaults:
            exists = conn.execute(
                text("SELECT 1 FROM system_settings WHERE key = :k"),
                {"k": k},
            ).fetchone()
            if not exists:
                conn.execute(
                    text(
                        "INSERT INTO system_settings (key, value_json, description, updated_at) "
                        "VALUES (:k, :v, :d, :ts)"
                    ),
                    {"k": k, "v": vj, "d": desc, "ts": now_str},
                )


def _mig_003_update_requests_table(engine: Engine) -> None:
    """Creates update_requests table for Admin-approved seamless desktop updates."""
    Base.metadata.create_all(engine)


MIGRATIONS: List[Tuple[str, str, Callable[[Engine], None]]] = [
    ("001", "initial_17_core_tables", _mig_001_initial_17_tables),
    ("002", "super_admin_email_and_autoupdate_settings", _mig_002_super_admin_email_and_autoupdate_settings),
    ("003", "update_requests_table", _mig_003_update_requests_table),
]


def run_migrations(database_url: str) -> List[str]:
    engine = build_engine(database_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(32) PRIMARY KEY,
                    name VARCHAR(160) NOT NULL,
                    applied_at TIMESTAMP NOT NULL
                )
                """
            )
        )
        applied = {
            r[0] for r in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        }

    newly_applied: List[str] = []
    for ver, name, fn in MIGRATIONS:
        if ver in applied:
            continue
        fn(engine)
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO schema_migrations (version, name, applied_at) VALUES (:v, :n, :ts)"),
                {"v": ver, "n": name, "ts": utcnow().strftime("%Y-%m-%d %H:%M:%S")},
            )
        newly_applied.append(f"{ver}_{name}")
        logger.info("Applied migration %s_%s", ver, name)
    return newly_applied


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    s = Settings()
    res = run_migrations(s.database_url)
    print("Migrations applied:", res or "Up to date (0 pending)")
