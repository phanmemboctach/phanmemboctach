"""
Database Backup & Restore Utility for QS BRIDGE & ROAD AUTOMATION Platform.
Supports SQLite online backup API (zero lock corruption) and PostgreSQL pg_dump/psql.
"""
from __future__ import annotations

import argparse
import datetime
import shutil
import sqlite3
import subprocess
from pathlib import Path

from ..config import Settings


def backup_database(settings: Settings, out_dir: Path | None = None) -> Path:
    dest_dir = Path(out_dir or settings.backup_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")

    if settings.database_url.startswith("sqlite:///"):
        src_path = Path(settings.database_url.replace("sqlite:///", "", 1))
        out_file = dest_dir / f"qs_platform_backup_{ts}.sqlite"
        with sqlite3.connect(str(src_path)) as src, sqlite3.connect(str(out_file)) as dst:
            src.backup(dst)
        return out_file

    out_file = dest_dir / f"qs_platform_backup_{ts}.sql"
    subprocess.run(["pg_dump", settings.database_url, "-f", str(out_file)], check=True)
    return out_file


def restore_database(settings: Settings, backup_file: Path) -> None:
    bfile = Path(backup_file).resolve()
    if not bfile.is_file():
        raise FileNotFoundError(f"Backup file not found: {bfile}")

    if settings.database_url.startswith("sqlite:///"):
        dst_path = Path(settings.database_url.replace("sqlite:///", "", 1))
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(bfile)) as src, sqlite3.connect(str(dst_path)) as dst:
            src.backup(dst)
        return

    subprocess.run(["psql", settings.database_url, "-f", str(bfile)], check=True)


def main():
    parser = argparse.ArgumentParser(description="Sao lưu và khôi phục CSDL QS Bridge & Road Platform")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    p_res = sub.add_parser("restore")
    p_res.add_argument("backup_file")
    args = parser.parse_args()
    settings = Settings()
    if args.cmd == "backup":
        out = backup_database(settings)
        print(f"BACKUP OK: {out}")
    else:
        restore_database(settings, Path(args.backup_file))
        print(f"RESTORE OK from: {args.backup_file}")


if __name__ == "__main__":
    main()
