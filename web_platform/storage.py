"""
Private Object/File Storage Manager for Software Release Installers.
Files are stored strictly outside any public web root and verified with streaming SHA-256.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import AsyncIterator, Tuple


def _safe_filename(name: str) -> str:
    base = Path(name or "installer.zip").name
    cleaned = re.sub(r"[^A-Za-z0-9._\-]+", "_", base)
    return cleaned[:160] or "installer.zip"


class PrivateReleaseStorage:
    def __init__(self, root_dir: Path):
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    async def save_stream(self, version: str, original_filename: str, stream_reader) -> Tuple[str, str, int, str]:
        """Stream-writes upload to private storage while computing SHA-256 and exact byte size."""
        ver_safe = re.sub(r"[^A-Za-z0-9._\-]+", "_", version.strip()) or "0.0.0"
        fname = _safe_filename(original_filename)
        rel_key = f"releases/{ver_safe}/{fname}"
        target = (self.root_dir / rel_key).resolve()
        if self.root_dir not in target.parents:
            raise ValueError("Invalid storage path")
        target.parent.mkdir(parents=True, exist_ok=True)

        hasher = hashlib.sha256()
        total_bytes = 0
        tmp_path = target.with_suffix(target.suffix + ".uploading")
        try:
            with tmp_path.open("wb") as fh:
                while True:
                    chunk = await stream_reader.read_chunk(size=1024 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    hasher.update(chunk)
                    total_bytes += len(chunk)
            tmp_path.replace(target)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        return fname, rel_key, total_bytes, hasher.hexdigest()

    def save_local_file(self, version: str, local_path: Path) -> Tuple[str, str, int, str]:
        """Copies a local build artifact into private storage with SHA-256 computation."""
        ver_safe = re.sub(r"[^A-Za-z0-9._\-]+", "_", version.strip()) or "0.0.0"
        fname = _safe_filename(local_path.name)
        rel_key = f"releases/{ver_safe}/{fname}"
        target = (self.root_dir / rel_key).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)

        hasher = hashlib.sha256()
        total_bytes = 0
        with local_path.open("rb") as src, target.open("wb") as dst:
            while True:
                buf = src.read(1024 * 1024)
                if not buf:
                    break
                dst.write(buf)
                hasher.update(buf)
                total_bytes += len(buf)
        return fname, rel_key, total_bytes, hasher.hexdigest()

    def resolve_path(self, storage_key: str) -> Path:
        p = (self.root_dir / storage_key).resolve()
        if self.root_dir not in p.parents or not p.is_file():
            raise FileNotFoundError(f"Release artifact not found: {storage_key}")
        return p
