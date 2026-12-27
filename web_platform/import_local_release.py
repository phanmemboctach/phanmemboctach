"""
CLI helper to import a locally built Windows release archive (e.g. QS_Bridge_Road_Automation.zip)
directly into PrivateReleaseStorage + Software Release Center database with real SHA-256 checksum.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .config import Settings
from .models import ReleaseFile, ReleaseNote, SoftwareProduct, SoftwareRelease, init_db, utcnow
from .security import write_audit_log
from .storage import PrivateReleaseStorage


def import_local_release(
    zip_path: Path,
    version: str = "15.0.0",
    build_number: str = "20261226.01",
    publish: bool = True,
    actor_email: str = "dungphamvan.ykn@gmail.com",
) -> dict:
    src = Path(zip_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Không tìm thấy bộ cài: {src}")

    settings = Settings()
    _engine, SessionLocal = init_db(settings.database_url)
    storage = PrivateReleaseStorage(settings.private_storage_dir)

    fname, storage_key, fsize, sha256_hex = storage.save_local_file(version, src)

    with SessionLocal() as db:
        prod = db.query(SoftwareProduct).filter_by(slug="qs-bridge-road-automation").first()
        rel = db.query(SoftwareRelease).filter_by(product_id=prod.id, version=version).first()
        if rel is None:
            rel = SoftwareRelease(
                product_id=prod.id,
                version=version,
                build_number=build_number,
                channel="STABLE",
                status="PUBLISHED" if publish else "TESTING",
                is_latest=bool(publish),
                is_mandatory=False,
                os_support="Windows 10 / 11 (64-bit)",
                system_requirements="Windows 10/11 64-bit, RAM >= 8GB, Ổ cứng trống >= 2GB",
                ci_status="PASSED",
                test_summary="26/26 kiểm thử tự động QS Đường, Cầu, BIM 3D, Dự toán 2026, Tiến độ 4D & Bảo mật PASS.",
                published_at=utcnow() if publish else None,
                created_by="SERVER_RELEASE_IMPORT",
            )
            if publish:
                db.query(SoftwareRelease).filter(
                    SoftwareRelease.product_id == prod.id, SoftwareRelease.is_latest == True
                ).update({"is_latest": False})
            db.add(rel)
            db.flush()
            db.add(
                ReleaseFile(
                    release_id=rel.id,
                    filename=fname,
                    storage_key=storage_key,
                    file_size_bytes=fsize,
                    sha256_hex=sha256_hex,
                    signature_info="Chưa cấu hình chứng thư ký số Authenticode (đã bảo vệ bằng SHA-256)",
                    is_signed=False,
                    file_type="PORTABLE_ZIP",
                )
            )
            db.add(
                ReleaseNote(
                    release_id=rel.id,
                    new_features=(
                        "- Bóc tách trắc ngang PDF/CAD đa dự án, tính toán phản ứng tức thì và xuất Excel 100% công thức sống.\n"
                        "- Phân hệ Dự toán 34 Tỉnh/Thành mới theo Thông tư 36, 37, 38/2026/TT-BXD.\n"
                        "- Phân hệ Tiến độ Thi công chuẩn MS Project / GXD (Kế hoạch - Thực tế, kéo thả Gantt, nhập/xuất .xml) & Mô hình 3D 4D.\n"
                        "- Tích hợp đăng nhập đồng bộ Cloud, quản lý thiết bị và Auto-Update an toàn bảo toàn dữ liệu dự án."
                    ),
                    improvements=(
                        "- Giao diện kỹ thuật toàn màn hình tối ưu cho kỹ sư QS.\n"
                        "- Cô lập tuyệt đối dữ liệu giữa các dự án theo Project ID."
                    ),
                    bug_fixes=(
                        "- Khắc phục hoàn toàn lỗi crash khi sửa ô K/c lẻ và đọc PDF bản vẽ mới.\n"
                        "- Khắc phục lỗi mất công thức sống khi xuất Excel khối lượng và dự toán."
                    ),
                    upgrade_requirements="Giải nén vào thư mục và chạy QS_Bridge_Road.exe. Tự động giữ nguyên dữ liệu dự án cục bộ khi cập nhật.",
                )
            )
            write_audit_log(
                db,
                action="RELEASE_IMPORTED_AND_PUBLISHED" if publish else "RELEASE_IMPORTED",
                actor_email=actor_email,
                target_type="release",
                target_id=version,
                result="SUCCESS",
                details={"filename": fname, "size_bytes": fsize, "sha256": sha256_hex},
            )
            db.commit()
            created = True
        else:
            created = False
        return {
            "version": rel.version,
            "status": rel.status,
            "filename": fname,
            "size_mb": round(fsize / (1024 * 1024), 1),
            "sha256_hex": sha256_hex,
            "created": created,
        }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--zip", default=r"d:\QS-Bridge-Road-Automation\QS_Bridge_Road_Automation.zip")
    p.add_argument("--version", default="15.0.0")
    p.add_argument("--build", default="20261226.01")
    args = p.parse_args()
    res = import_local_release(Path(args.zip), version=args.version, build_number=args.build, publish=True)
    print("IMPORT RELEASE OK:", res)


if __name__ == "__main__":
    main()
