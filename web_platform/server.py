"""
QS BRIDGE & ROAD AUTOMATION — Production Web Server & REST API (aiohttp + SQLAlchemy 2.0).
Serves:
  1. Official Corporate Website (/, /features, /releases, /download, /support, /login, /register, /account)
  2. Admin Management Portal & Software Release Center (/admin)
  3. Full Authenticated REST API (Auth, Email Verification, Approval, MFA, RBAC, Devices, Releases,
     Signed Downloads, Desktop Auto-Update, Notifications, Support Tickets, Audit Logs, CI/CD Upload)
"""
from __future__ import annotations

import csv
import datetime
import io
import json
import logging
import re
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import jinja2
from aiohttp import web
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from .config import BASE_DIR, Settings
from .du_toan_data import (
    ARTICLE_BY_SLUG,
    ARTICLES,
    CATEGORIES,
    CATEGORY_BY_SLUG,
    get_articles,
    get_categories_with_counts,
    get_recent_articles,
    load_du_toan_dataset,
)
from .email_service import EmailService
from .models import (
    AuditLog,
    Device,
    DownloadLog,
    EmailVerification,
    Notification,
    NotificationReceipt,
    ReleaseFile,
    ReleaseNote,
    Role,
    SoftwareProduct,
    SoftwareRelease,
    SupportTicket,
    SystemSetting,
    UpdateRequest,
    User,
    UserRole,
    UserSession,
    init_db,
    new_uuid,
    utcnow,
)
from .security import (
    ACTIVE_USER_STATUSES,
    RateLimiter,
    build_otpauth_uri,
    count_super_admins,
    create_access_token,
    create_signed_download_token,
    create_trusted_admin_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    generate_secure_token,
    generate_totp_secret,
    get_user_roles_and_permissions,
    hash_password,
    is_user_active,
    sha256_token,
    validate_email,
    validate_password_strength,
    verify_password,
    verify_signed_download_token,
    verify_totp,
    verify_trusted_admin_token,
    write_audit_log,
)
from .storage import PrivateReleaseStorage

logger = logging.getLogger("qs_platform.server")


def parse_semver(ver: str) -> Tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", str(ver or "0"))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def fmt_dt(dt: Optional[datetime.datetime]) -> Optional[str]:
    if not dt:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def fmt_size(num_bytes: int) -> str:
    b = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024.0 or unit == "GB":
            return f"{b:,.1f} {unit}" if unit != "B" else f"{int(b)} B"
        b /= 1024.0
    return f"{b:,.1f} GB"


def _client_ip(request: web.Request) -> str:
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()[:60]
    return (request.remote or "unknown")[:60]


def _json_error(message: str, status: int = 400, code: str = "ERROR", extra: Optional[Dict[str, Any]] = None) -> web.Response:
    payload: Dict[str, Any] = {"ok": False, "error": message, "code": code}
    if extra:
        payload.update(extra)
    return web.json_response(payload, status=status)


def _security_headers_middleware():
    @web.middleware
    async def middleware(request: web.Request, handler):
        resp = await handler(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return resp
    return middleware


class PlatformApp:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()
        self.engine, self.SessionLocal = init_db(self.settings.database_url)
        self.storage = PrivateReleaseStorage(self.settings.private_storage_dir)
        self.email = EmailService(self.settings)
        self.rate_limiter = RateLimiter()
        self.jinja = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(BASE_DIR / "templates")),
            autoescape=jinja2.select_autoescape(["html", "xml"]),
        )
        self.jinja.filters["fmt_size"] = fmt_size
        self._register_otps: Dict[str, Dict[str, Any]] = {}
        self._sync_default_release_manifest()

    def _sync_default_release_manifest(self) -> None:
        manifest_path = BASE_DIR / "default_release.json"
        if not manifest_path.is_file():
            return
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            ver = str(m.get("version") or "").strip()
            dl_url = str(m.get("download_url") or "").strip()
            if not ver or not dl_url:
                return
            with self.SessionLocal() as db:
                prod = db.query(SoftwareProduct).filter_by(slug="qs-bridge-road-automation").first()
                if not prod:
                    return
                rel = db.query(SoftwareRelease).filter_by(product_id=prod.id, version=ver).first()
                if rel is None:
                    db.query(SoftwareRelease).filter(
                        SoftwareRelease.product_id == prod.id,
                        SoftwareRelease.is_latest == True,
                    ).update({"is_latest": False})
                    rel = SoftwareRelease(
                        product_id=prod.id,
                        version=ver,
                        build_number=str(m.get("build_number") or ""),
                        channel="STABLE",
                        status="PUBLISHED",
                        is_latest=True,
                        is_mandatory=False,
                        os_support=str(m.get("os_support") or "Windows 10 / 11 (64-bit)"),
                        system_requirements=str(m.get("system_requirements") or "Windows 10/11 64-bit, RAM >= 8GB"),
                        ci_status="PASSED",
                        test_summary="Phiên bản phát hành chính thức qua CDN GitHub Releases (SHA-256 verified).",
                        published_at=utcnow(),
                        created_by="RELEASE_MANIFEST_SEED",
                    )
                    db.add(rel)
                    db.flush()
                    db.add(ReleaseFile(
                        release_id=rel.id,
                        filename=str(m.get("filename") or "QS_Bridge_Road_Automation.zip"),
                        storage_key=dl_url,
                        file_size_bytes=int(m.get("file_size_bytes") or 0),
                        sha256_hex=str(m.get("sha256_hex") or ""),
                        signature_info="Xác minh toàn vẹn SHA-256 (GitHub Releases CDN)",
                        is_signed=False,
                        file_type="PORTABLE_ZIP",
                    ))
                    db.add(ReleaseNote(
                        release_id=rel.id,
                        new_features=str(m.get("new_features") or ""),
                        improvements=str(m.get("improvements") or ""),
                        bug_fixes=str(m.get("bug_fixes") or ""),
                        upgrade_requirements="Giải nén vào thư mục và chạy QS_Bridge_Road.exe. Tự động giữ nguyên dữ liệu dự án cục bộ.",
                    ))
                    db.commit()
        except Exception as exc:
            logger.warning("Could not sync default_release.json: %s", exc)

    def _render(self, template_name: str, **ctx) -> web.Response:
        tmpl = self.jinja.get_template(template_name)
        html = tmpl.render(
            base_url=self.settings.public_base_url,
            google_site_verification=self.settings.google_site_verification,
            **ctx,
        )
        return web.Response(text=html, content_type="text/html")

    def _extract_token(self, request: web.Request) -> Optional[str]:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        cookie_tok = request.cookies.get("qs_access_token")
        return cookie_tok.strip() if cookie_tok else None

    def _authenticate(self, db: Session, request: web.Request) -> Tuple[Optional[User], Optional[UserSession], List[str], set]:
        tok = self._extract_token(request)
        if not tok:
            return None, None, [], set()
        payload = decode_access_token(self.settings, tok)
        if not payload:
            return None, None, [], set()
        uid = payload.get("sub")
        sid = payload.get("sid")
        sess = db.query(UserSession).filter_by(id=sid, user_id=uid).first()
        if not sess or sess.revoked_at is not None or sess.expires_at < utcnow():
            return None, None, [], set()
        user = db.query(User).filter_by(id=uid).first()
        if not user:
            return None, None, [], set()
        roles, perms = get_user_roles_and_permissions(db, user.id)
        return user, sess, roles, perms

    def _require_auth(self, db: Session, request: web.Request, *, allow_unapproved: bool = False):
        user, sess, roles, perms = self._authenticate(db, request)
        if not user or not sess:
            return None, None, [], set(), _json_error("Vui lòng đăng nhập để tiếp tục.", 401, "UNAUTHORIZED")
        if user.status in ("SUSPENDED", "REVOKED"):
            return None, None, [], set(), _json_error(
                f"Tài khoản đang ở trạng thái {user.status}. Không được phép truy cập.", 403, "ACCOUNT_BLOCKED"
            )
        if not allow_unapproved and not is_user_active(user.status):
            return None, None, [], set(), _json_error(
                f"Tài khoản hiện đang ở trạng thái {user.status}, chưa được Admin phê duyệt.", 403, "NOT_APPROVED"
            )
        return user, sess, roles, perms, None

    def _require_perm(self, db: Session, request: web.Request, permission: str, *, super_admin_only: bool = False):
        user, sess, roles, perms, err = self._require_auth(db, request, allow_unapproved=False)
        if err:
            return None, None, [], set(), err
        if super_admin_only and "SUPER_ADMIN" not in roles:
            write_audit_log(
                db, "ACCESS_DENIED", user.id, user.email, "permission", permission, "DENIED", _client_ip(request),
                {"reason": "super_admin_required"},
            )
            db.commit()
            return None, None, [], set(), _json_error("Thao tác này chỉ dành cho Super Admin.", 403, "FORBIDDEN")
        if permission not in perms:
            write_audit_log(
                db, "ACCESS_DENIED", user.id, user.email, "permission", permission, "DENIED", _client_ip(request),
                {"roles": roles},
            )
            db.commit()
            return None, None, [], set(), _json_error("Bạn không có quyền thực hiện thao tác này.", 403, "FORBIDDEN")
        return user, sess, roles, perms, None

    def _serialize_release(self, rel: SoftwareRelease) -> Dict[str, Any]:
        files = [
            {
                "id": f.id,
                "filename": f.filename,
                "file_size_bytes": f.file_size_bytes,
                "file_size_label": fmt_size(f.file_size_bytes),
                "sha256_hex": f.sha256_hex,
                "signature_info": f.signature_info,
                "is_signed": f.is_signed,
                "file_type": f.file_type,
                "uploaded_at": fmt_dt(f.uploaded_at),
            }
            for f in (rel.files or [])
        ]
        notes = rel.notes
        return {
            "id": rel.id,
            "version": rel.version,
            "build_number": rel.build_number,
            "channel": rel.channel,
            "status": rel.status,
            "is_latest": rel.is_latest,
            "is_mandatory": rel.is_mandatory,
            "min_supported_version": rel.min_supported_version,
            "os_support": rel.os_support,
            "system_requirements": rel.system_requirements,
            "ci_status": rel.ci_status,
            "test_summary": rel.test_summary,
            "built_at": fmt_dt(rel.built_at),
            "published_at": fmt_dt(rel.published_at),
            "files": files,
            "notes": {
                "new_features": notes.new_features if notes else "",
                "improvements": notes.improvements if notes else "",
                "bug_fixes": notes.bug_fixes if notes else "",
                "known_issues": notes.known_issues if notes else "",
                "upgrade_requirements": notes.upgrade_requirements if notes else "",
            },
        }

    def _get_setting(self, db: Session, key: str, default: Any) -> Any:
        row = db.query(SystemSetting).filter_by(key=key).first()
        if not row:
            return default
        try:
            return json.loads(row.value_json)
        except Exception:
            return default

    # =========================================================================
    # WEB PAGES (PUBLIC WEBSITE + ADMIN PORTAL)
    # =========================================================================
    async def page_robots_txt(self, request: web.Request) -> web.Response:
        base = self.settings.public_base_url.rstrip("/")
        body = (
            "User-agent: *\n"
            "Allow: /\n"
            "Allow: /favicon.ico\n"
            "Allow: /static/\n"
            "Allow: /features\n"
            "Allow: /du-toan\n"
            "Allow: /tra-dinh-muc\n"
            "Allow: /releases\n"
            "Allow: /download\n"
            "Allow: /support\n"
            "Allow: /lien-he\n"
            "Disallow: /admin\n"
            "Disallow: /api/\n"
            f"Sitemap: {base}/sitemap.xml\n"
        )
        return web.Response(text=body, content_type="text/plain")

    async def page_favicon_ico(self, request: web.Request) -> web.StreamResponse:
        img_dir = BASE_DIR / "static" / "images"
        ico_path = img_dir / "favicon.ico"
        if ico_path.is_file():
            return web.FileResponse(
                ico_path,
                headers={"Content-Type": "image/x-icon", "Cache-Control": "public, max-age=86400"},
            )
        return web.FileResponse(img_dir / "logo_qs.png")

    async def page_apple_touch_icon(self, request: web.Request) -> web.StreamResponse:
        img_dir = BASE_DIR / "static" / "images"
        p = img_dir / "apple-touch-icon.png"
        if p.is_file():
            return web.FileResponse(
                p,
                headers={"Content-Type": "image/png", "Cache-Control": "public, max-age=86400"},
            )
        return web.FileResponse(img_dir / "logo_qs.png")

    async def page_site_webmanifest(self, request: web.Request) -> web.Response:
        manifest = {
            "name": "QS BRIDGE & ROAD AUTOMATION",
            "short_name": "PhanMemBocTach",
            "icons": [
                {"src": "/static/images/favicon-48x48.png", "sizes": "48x48", "type": "image/png"},
                {"src": "/static/images/favicon-96x96.png", "sizes": "96x96", "type": "image/png"},
                {"src": "/static/images/favicon-192x192.png", "sizes": "192x192", "type": "image/png"},
            ],
            "theme_color": "#0B3B49",
            "background_color": "#0B3B49",
            "display": "standalone",
        }
        return web.json_response(
            manifest,
            content_type="application/manifest+json",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    async def page_sitemap_xml(self, request: web.Request) -> web.Response:
        base = self.settings.public_base_url.rstrip("/")
        pages = [
            "/", "/features", "/du-toan", "/tra-dinh-muc", "/releases", "/download", "/support", "/lien-he", "/register", "/login",
            *[f"/du-toan/nhom/{c['slug']}" for c in CATEGORIES],
            *[f"/du-toan/bai-viet/{a['slug']}" for a in ARTICLES],
        ]
        items = "".join(
            f"<url><loc>{base}{p}</loc><changefreq>weekly</changefreq><priority>{'1.0' if p == '/' else '0.8'}</priority></url>"
            for p in pages
        )
        xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>'
        return web.Response(text=xml, content_type="application/xml")

    async def page_home(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            latest = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter_by(status="PUBLISHED", is_latest=True)
                .first()
            )
            latest_data = self._serialize_release(latest) if latest else None
        return self._render("home.html", active_nav="home", latest_release=latest_data)

    async def page_features(self, request: web.Request) -> web.Response:
        return self._render("features.html", active_nav="features")

    async def page_du_toan(self, request: web.Request) -> web.Response:
        return self._render(
            "du_toan.html",
            active_nav="du_toan",
            categories=get_categories_with_counts(),
            recent_articles=get_recent_articles(8),
        )

    async def page_du_toan_category(self, request: web.Request) -> web.Response:
        slug = request.match_info.get("slug", "").strip()
        cat = CATEGORY_BY_SLUG.get(slug)
        if not cat:
            raise web.HTTPNotFound(text="Không tìm thấy danh mục tài liệu.")
        return self._render(
            "du_toan_category.html",
            active_nav="du_toan",
            page_heading=cat["name"],
            archive_heading=f"LƯU TRỮ DANH MỤC: {cat['name']}",
            page_description=cat["description"],
            current_label=cat["name"],
            current_slug=slug,
            articles=get_articles(category_slug=slug),
            categories=get_categories_with_counts(),
            recent_articles=get_recent_articles(7),
            search_query="",
        )

    async def page_du_toan_search(self, request: web.Request) -> web.Response:
        q = request.query.get("q", "").strip()
        arts = get_articles(query=q)
        return self._render(
            "du_toan_category.html",
            active_nav="du_toan",
            page_heading=f"Tìm kiếm: {q}" if q else "Tất cả tài liệu Dự toán",
            archive_heading=f"KẾT QUẢ TÌM KIẾM: \"{q}\" ({len(arts)} BÀI)" if q else f"TẤT CẢ TÀI LIỆU DỰ TOÁN ({len(arts)} BÀI)",
            page_description="Tra cứu văn bản pháp lý, định mức Thông tư 38/2026, đơn giá 34 tỉnh và hướng dẫn bóc tách khối lượng.",
            current_label="Tìm kiếm",
            current_slug="",
            articles=arts,
            categories=get_categories_with_counts(),
            recent_articles=get_recent_articles(7),
            search_query=q,
        )

    async def page_du_toan_article(self, request: web.Request) -> web.Response:
        slug = request.match_info.get("slug", "").strip()
        art = ARTICLE_BY_SLUG.get(slug)
        if not art:
            raise web.HTTPNotFound(text="Không tìm thấy bài viết.")
        cat = CATEGORY_BY_SLUG.get(art["category"], {"slug": "van-ban-quy-dinh", "name": "Dự toán"})
        related = [a for a in get_articles(category_slug=art["category"]) if a["slug"] != slug][:4]
        return self._render(
            "du_toan_article.html",
            active_nav="du_toan",
            article=art,
            category=cat,
            related_articles=related,
            categories=get_categories_with_counts(),
            recent_articles=get_recent_articles(7),
        )

    async def page_tra_dinh_muc(self, request: web.Request) -> web.Response:
        return self._render("tra_dinh_muc.html", active_nav="tra_dinh_muc")

    async def api_du_toan_dataset(self, request: web.Request) -> web.Response:
        return web.json_response(load_du_toan_dataset())

    async def page_releases(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            rels = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter(SoftwareRelease.status == "PUBLISHED")
                .order_by(desc(SoftwareRelease.published_at), desc(SoftwareRelease.created_at))
                .all()
            )
            rel_list = [self._serialize_release(r) for r in rels]
        return self._render("releases.html", active_nav="releases", releases=rel_list)

    async def page_download(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            latest = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter_by(status="PUBLISHED", is_latest=True)
                .first()
            )
            latest_data = self._serialize_release(latest) if latest else None
        return self._render("download.html", active_nav="download", latest_release=latest_data)

    async def page_support(self, request: web.Request) -> web.Response:
        return self._render("support.html", active_nav="support")

    async def page_contact(self, request: web.Request) -> web.Response:
        return self._render("contact.html", active_nav="contact")

    async def page_login(self, request: web.Request) -> web.Response:
        return self._render("auth_login.html", active_nav="login")

    async def page_register(self, request: web.Request) -> web.Response:
        return self._render("auth_register.html", active_nav="register")

    async def page_verify_email(self, request: web.Request) -> web.Response:
        token = request.query.get("token", "").strip()
        result_msg = ""
        ok = False
        if token:
            ok, result_msg = await self._verify_email_token_impl(token, _client_ip(request))
        else:
            result_msg = "Thiếu mã xác thực email. Vui lòng kiểm tra lại đường dẫn trong hộp thư của bạn."
        return self._render("verify_email.html", active_nav="", ok=ok, message=result_msg)

    async def page_account(self, request: web.Request) -> web.Response:
        return self._render("account.html", active_nav="account")

    async def page_admin(self, request: web.Request) -> web.Response:
        return self._render("admin.html", active_nav="admin")

    async def page_admin_setup(self, request: web.Request) -> web.Response:
        token = request.query.get("token", "").strip()
        if not token:
            return self._render("admin_setup.html", active_nav="", valid=False, error_message="Thiếu mã thiết lập Super Admin.")
        with self.SessionLocal() as db:
            ev = db.query(EmailVerification).filter_by(token_hash=sha256_token(token), purpose="ADMIN_INITIAL_SETUP").first()
            if not ev or ev.used_at is not None or ev.expires_at < utcnow():
                return self._render(
                    "admin_setup.html", active_nav="", valid=False,
                    error_message="Liên kết thiết lập không hợp lệ, đã sử dụng hoặc đã hết hạn.",
                )
            user = db.query(User).filter_by(id=ev.user_id).first()
            if not user or not user.mfa_secret_enc:
                return self._render("admin_setup.html", active_nav="", valid=False, error_message="Tài khoản Super Admin không hợp lệ.")
            totp_sec = decrypt_secret(self.settings.secret_key, user.mfa_secret_enc)
            return self._render(
                "admin_setup.html", active_nav="", valid=True, token=token,
                admin_email=user.email, totp_secret=totp_sec,
            )

    async def api_admin_initial_setup(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")
        token = str(body.get("token") or "").strip()
        password = str(body.get("password") or "")
        confirm = str(body.get("confirm_password") or password)
        mfa_code = str(body.get("mfa_code") or "").strip()

        if not token:
            return _json_error("Thiếu mã thiết lập một lần.")
        try:
            validate_password_strength(password)
        except ValueError as ve:
            return _json_error(str(ve))
        if password != confirm:
            return _json_error("Mật khẩu nhập lại không khớp.")

        with self.SessionLocal() as db:
            ev = db.query(EmailVerification).filter_by(token_hash=sha256_token(token), purpose="ADMIN_INITIAL_SETUP").first()
            if not ev or ev.used_at is not None or ev.expires_at < utcnow():
                return _json_error("Liên kết thiết lập không hợp lệ, đã sử dụng hoặc đã hết hạn.", 400, "INVALID_SETUP_TOKEN")
            user = db.query(User).filter_by(id=ev.user_id).first()
            if not user or not user.mfa_secret_enc:
                return _json_error("Tài khoản Super Admin không tồn tại.", 404)
            totp_sec = decrypt_secret(self.settings.secret_key, user.mfa_secret_enc)
            if not verify_totp(totp_sec, mfa_code):
                return _json_error("Mã MFA 6 số không đúng. Vui lòng kiểm tra đồng hồ ứng dụng Authenticator.", 400, "INVALID_MFA")

            user.password_hash = hash_password(password)
            user.status = "ACTIVE"
            user.email_verified_at = user.email_verified_at or utcnow()
            user.mfa_enabled = True
            ev.used_at = utcnow()
            write_audit_log(db, "SUPER_ADMIN_PASSWORD_MFA_SETUP", user.id, user.email, "user", user.id, "SUCCESS", ip)
            uid_sa = user.id
            db.commit()

        resp = web.json_response({"ok": True, "message": "Thiết lập mật khẩu & MFA Super Admin thành công! Thiết bị này đã được ghi nhớ tin cậy."})
        resp.set_cookie(
            "qs_trusted_admin",
            create_trusted_admin_token(self.settings, uid_sa, ttl_days=365),
            httponly=True,
            samesite="Lax",
            secure=self.settings.cookie_secure,
            max_age=365 * 86400,
            path="/",
        )
        return resp

    def _get_owner_admin_email(self, db: Session) -> Optional[str]:
        row = (
            db.query(User.email)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .filter(Role.code == "SUPER_ADMIN")
            .first()
        )
        if row and row[0]:
            return str(row[0])
        return self.settings.admin_email or None

    def _issue_admin_email_action_links(self, db: Session, target_user_id: str) -> Tuple[str, str, str, str]:
        # Invalidate previous unused approve/reject links for this user
        db.query(EmailVerification).filter(
            EmailVerification.user_id == target_user_id,
            EmailVerification.purpose.in_(["ADMIN_APPROVE_USER", "ADMIN_REJECT_USER"]),
            EmailVerification.used_at.is_(None),
        ).update({"used_at": utcnow()}, synchronize_session=False)

        raw_app = generate_secure_token(32)
        raw_rej = generate_secure_token(32)
        exp = utcnow() + datetime.timedelta(hours=72)
        db.add(EmailVerification(user_id=target_user_id, token_hash=sha256_token(raw_app), purpose="ADMIN_APPROVE_USER", expires_at=exp))
        db.add(EmailVerification(user_id=target_user_id, token_hash=sha256_token(raw_rej), purpose="ADMIN_REJECT_USER", expires_at=exp))
        base = self.settings.public_base_url
        return (
            f"{base}/admin/email-action?token={raw_app}",
            f"{base}/admin/email-action?token={raw_rej}",
            raw_app,
            raw_rej,
        )

    def _create_admin_update_action_links(self, db: Session, user_id: str, req_id: str) -> Tuple[str, str, str, str]:
        """Creates 1-click signed email approval/rejection URLs for an UpdateRequest (72h TTL)."""
        raw_app = generate_secure_token(36)
        raw_rej = generate_secure_token(36)
        exp = utcnow() + datetime.timedelta(hours=72)
        db.add(EmailVerification(user_id=user_id, token_hash=sha256_token(raw_app), purpose="ADMIN_APPROVE_UPDATE", expires_at=exp))
        db.add(EmailVerification(user_id=user_id, token_hash=sha256_token(raw_rej), purpose="ADMIN_REJECT_UPDATE", expires_at=exp))
        base = self.settings.public_base_url.rstrip("/")
        return (
            f"{base}/admin/email-action?token={raw_app}&req_id={req_id}",
            f"{base}/admin/email-action?token={raw_rej}&req_id={req_id}",
            raw_app,
            raw_rej,
        )

    async def page_admin_email_action(self, request: web.Request) -> web.Response:
        token = request.query.get("token", "").strip()
        req_id = request.query.get("req_id", "").strip()
        if not token:
            return self._render("verify_email.html", active_nav="", ok=False, message="Thiếu mã phê duyệt trong liên kết email.")

        ip = _client_ip(request)
        with self.SessionLocal() as db:
            ev = (
                db.query(EmailVerification)
                .filter(
                    EmailVerification.token_hash == sha256_token(token),
                    EmailVerification.purpose.in_([
                        "ADMIN_APPROVE_USER",
                        "ADMIN_REJECT_USER",
                        "ADMIN_APPROVE_UPDATE",
                        "ADMIN_REJECT_UPDATE",
                    ]),
                )
                .first()
            )
            if not ev or ev.used_at is not None or ev.expires_at < utcnow():
                return self._render(
                    "verify_email.html", active_nav="", ok=False,
                    message="Liên kết phê duyệt này không hợp lệ, đã được sử dụng hoặc đã hết hạn.",
                )
            target = db.query(User).filter_by(id=ev.user_id).first()
            if not target:
                return self._render("verify_email.html", active_nav="", ok=False, message="Không tìm thấy tài khoản người dùng.")

            admin_email = self._get_owner_admin_email(db) or "admin"

            # Handle 1-Click Update Approval / Rejection from Gmail
            if ev.purpose in ("ADMIN_APPROVE_UPDATE", "ADMIN_REJECT_UPDATE"):
                db.query(EmailVerification).filter(
                    EmailVerification.user_id == target.id,
                    EmailVerification.purpose.in_(["ADMIN_APPROVE_UPDATE", "ADMIN_REJECT_UPDATE"]),
                    EmailVerification.used_at.is_(None),
                ).update({"used_at": utcnow()}, synchronize_session=False)

                q = db.query(UpdateRequest).filter(UpdateRequest.user_id == target.id)
                upd_req = q.filter(UpdateRequest.id == req_id).first() if req_id else q.filter(UpdateRequest.status == "PENDING").order_by(desc(UpdateRequest.created_at)).first()
                if not upd_req:
                    db.commit()
                    return self._render("verify_email.html", active_nav="", ok=False, message="Không tìm thấy yêu cầu cập nhật tương ứng.")

                to_ver = upd_req.to_version
                if ev.purpose == "ADMIN_APPROVE_UPDATE":
                    upd_req.status = "APPROVED"
                    upd_req.decided_by = admin_email
                    upd_req.decided_at = utcnow()
                    notif = Notification(
                        title=f"Đã phê duyệt cập nhật phiên bản v{to_ver}",
                        body=f"Quản trị viên đã phê duyệt yêu cầu cập nhật phần mềm của bạn lên v{to_ver}. Phần mềm sẽ tự động cập nhật mà không cần cài đặt lại.",
                        notif_type="NEW_VERSION",
                        priority="HIGH",
                        target_scope="APPROVED",
                        channels="DESKTOP,EMAIL",
                        sent_count=1,
                        created_by=admin_email,
                    )
                    db.add(notif)
                    db.flush()
                    db.add(NotificationReceipt(notification_id=notif.id, user_id=target.id, email_status="SENT", email_sent_at=utcnow()))
                    write_audit_log(db, "UPDATE_REQUEST_APPROVED_VIA_EMAIL", None, admin_email, "update_request", upd_req.id, "SUCCESS", ip, {"user": target.email, "to_version": to_ver})
                    msg = f"Đã PHÊ DUYỆT cập nhật lên phiên bản v{to_ver} cho {target.full_name} ({target.email})! Phần mềm trên máy người dùng sẽ tự động nâng cấp ngay."
                    is_upd_ok = True
                else:
                    upd_req.status = "REJECTED"
                    upd_req.decided_by = admin_email
                    upd_req.decided_at = utcnow()
                    write_audit_log(db, "UPDATE_REQUEST_REJECTED_VIA_EMAIL", None, admin_email, "update_request", upd_req.id, "SUCCESS", ip, {"user": target.email, "to_version": to_ver})
                    msg = f"Đã TỪ CHỐI yêu cầu cập nhật phiên bản v{to_ver} của {target.full_name} ({target.email})."
                    is_upd_ok = False
                t_email, t_name = target.email, target.full_name
                db.commit()
                if is_upd_ok:
                    await self.email.send_user_update_approved(t_email, t_name, to_ver)
                return self._render("verify_email.html", active_nav="", ok=True, message=msg)

            # Handle 1-Click Account Approval / Rejection from Gmail
            db.query(EmailVerification).filter(
                EmailVerification.user_id == target.id,
                EmailVerification.purpose.in_(["ADMIN_APPROVE_USER", "ADMIN_REJECT_USER"]),
                EmailVerification.used_at.is_(None),
            ).update({"used_at": utcnow()}, synchronize_session=False)

            if ev.purpose == "ADMIN_APPROVE_USER":
                target.status = "APPROVED"
                target.email_verified_at = target.email_verified_at or utcnow()
                target.approved_at = utcnow()
                target.rejection_reason = None
                write_audit_log(db, "USER_APPROVED_VIA_EMAIL", None, admin_email, "user", target.id, "SUCCESS", ip, {"email": target.email})
                msg = f"Đã CHẤP NHẬN (Phê duyệt) tài khoản {target.full_name} ({target.email}) thành công! Người dùng đã có thể tải và đăng nhập phần mềm."
                is_approve = True
            else:
                target.status = "REJECTED"
                target.rejection_reason = "Từ chối bởi Quản trị viên qua email."
                write_audit_log(db, "USER_REJECTED_VIA_EMAIL", None, admin_email, "user", target.id, "SUCCESS", ip, {"email": target.email})
                msg = f"Đã TỪ CHỐI tài khoản {target.full_name} ({target.email})."
                is_approve = False

            t_email, t_name = target.email, target.full_name
            db.commit()

        if is_approve:
            await self.email.send_account_approved(t_email, t_name, f"{self.settings.public_base_url}/download")
        else:
            await self.email.send_account_rejected(t_email, t_name, "Từ chối bởi Quản trị viên.")
        return self._render("verify_email.html", active_nav="", ok=True, message=msg)

    # =========================================================================
    # AUTHENTICATION, EMAIL VERIFICATION, MFA & SESSIONS API
    # =========================================================================
    DISPOSABLE_EMAIL_DOMAINS = {
        "10minutemail.com", "10minutemail.net", "tempmail.com", "temp-mail.org", "temp-mail.io",
        "guerrillamail.com", "guerrillamail.net", "guerrillamail.org", "sharklasers.com",
        "mailinator.com", "yopmail.com", "yopmail.fr", "trashmail.com", "trashmail.me",
        "getnada.com", "dispostable.com", "fakeinbox.com", "maildrop.cc", "mohmal.com",
        "mintemail.com", "throwawaymail.com", "emailondeck.com", "moakt.com", "mailnesia.com",
        "spamgourmet.com", "mytemp.email", "tmpmail.org", "tmpmail.net", "dropmail.me",
    }

    def _is_disposable_email(self, email: str) -> bool:
        domain = email.rsplit("@", 1)[-1].lower().strip()
        if domain in self.DISPOSABLE_EMAIL_DOMAINS:
            return True
        if any(domain.endswith("." + d) for d in self.DISPOSABLE_EMAIL_DOMAINS):
            return True
        return False

    async def api_send_register_otp(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")
        try:
            email = validate_email(body.get("email", ""))
        except ValueError as ve:
            return _json_error(str(ve))
        if self._is_disposable_email(email):
            return _json_error(
                "Không cho phép dùng email ảo / email tạm thời. Vui lòng nhập Gmail hoặc Email công việc chính chủ của bạn.",
                400,
                "DISPOSABLE_EMAIL_BLOCKED",
            )
        with self.SessionLocal() as db:
            if db.query(User).filter_by(email=email).first():
                return _json_error("Email này đã được đăng ký trong hệ thống.", 409, "EMAIL_EXISTS")

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        self._register_otps[email] = {
            "hash": sha256_token(otp_code),
            "expires_at": utcnow() + datetime.timedelta(minutes=10),
            "attempts": 0,
        }
        res = await self.email.send_register_otp_email(email, otp_code)
        if res.get("status") == "FAILED":
            return _json_error("Không thể gửi mã OTP tới địa chỉ email này. Vui lòng kiểm tra lại đúng Gmail chính chủ.", 502)
        out: Dict[str, Any] = {
            "ok": True,
            "message": f"Đã gửi mã xác thực 6 số (OTP) vào hộp thư {email}. Vui lòng mở Gmail của bạn để lấy mã (hiệu lực 10 phút).",
        }
        if not self.email.smtp_configured and self.settings.env != "production":
            out["dev_otp_code"] = otp_code
        return web.json_response(out)

    async def api_register(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")

        full_name = str(body.get("full_name") or "").strip()
        raw_email = str(body.get("email") or "").strip()
        password = str(body.get("password") or "")
        confirm_password = str(body.get("confirm_password") or password)
        organization = str(body.get("organization") or "").strip()[:180]
        phone = str(body.get("phone") or "").strip()[:36]
        otp_code = str(body.get("otp_code") or "").strip()
        require_otp = bool(body.get("require_otp", False))

        if len(full_name) < 2:
            return _json_error("Vui lòng nhập Họ và tên hợp lệ.")
        try:
            email = validate_email(raw_email)
            validate_password_strength(password)
        except ValueError as ve:
            return _json_error(str(ve))
        if self._is_disposable_email(email):
            return _json_error(
                "Không cho phép sử dụng email ảo / email tạm thời. Vui lòng dùng Gmail chính chủ của bạn.",
                400,
                "DISPOSABLE_EMAIL_BLOCKED",
            )
        if password != confirm_password:
            return _json_error("Mật khẩu nhập lại không khớp.")

        otp_verified = False
        if require_otp or otp_code:
            rec = self._register_otps.get(email)
            if not rec or rec["expires_at"] < utcnow():
                return _json_error(
                    "Chưa có mã OTP hợp lệ hoặc mã đã hết hạn. Vui lòng nhấn 'Gửi mã OTP' và nhập đúng mã 6 số trong Gmail chính chủ của bạn.",
                    400,
                    "OTP_EXPIRED",
                )
            if rec["attempts"] >= 5:
                self._register_otps.pop(email, None)
                return _json_error("Bạn đã nhập sai mã OTP quá 5 lần. Vui lòng yêu cầu gửi lại mã mới.", 400, "OTP_LOCKED")
            if not otp_code or sha256_token(otp_code) != rec["hash"]:
                rec["attempts"] += 1
                return _json_error(
                    "Mã xác thực OTP 6 số không chính xác. Bạn bắt buộc phải dùng Gmail chính chủ để nhận mã.",
                    400,
                    "INVALID_OTP",
                )
            self._register_otps.pop(email, None)
            otp_verified = True

        with self.SessionLocal() as db:
            if db.query(User).filter_by(email=email).first():
                return _json_error("Email này đã được đăng ký trong hệ thống.", 409, "EMAIL_EXISTS")

            default_max_dev = int(self._get_setting(db, "default_max_devices", self.settings.default_max_devices))
            user = User(
                full_name=full_name,
                email=email,
                password_hash=hash_password(password),
                organization=organization,
                phone=phone,
                status="PENDING_APPROVAL" if otp_verified else "PENDING_EMAIL",
                email_verified_at=utcnow() if otp_verified else None,
                max_devices=default_max_dev,
            )
            db.add(user)
            db.flush()

            role_user = db.query(Role).filter_by(code="USER").first()
            if role_user:
                db.add(UserRole(user_id=user.id, role_id=role_user.id, assigned_by="SELF_REGISTER"))

            raw_tok = generate_secure_token(32)
            if not otp_verified:
                ev = EmailVerification(
                    user_id=user.id,
                    token_hash=sha256_token(raw_tok),
                    purpose="VERIFY_EMAIL",
                    expires_at=utcnow() + datetime.timedelta(hours=self.settings.email_verify_ttl_hours),
                )
                db.add(ev)
            write_audit_log(
                db, "USER_REGISTER", user.id, email, "user", user.id, "SUCCESS", ip,
                {"org": organization, "otp_verified": otp_verified},
            )
            admin_email = self._get_owner_admin_email(db)
            app_url = rej_url = app_tok = rej_tok = None
            if admin_email and admin_email != email:
                app_url, rej_url, app_tok, rej_tok = self._issue_admin_email_action_links(db, user.id)
            db.commit()

        email_res: Dict[str, Any] = {"mode": "OTP_VERIFIED"}
        if not otp_verified:
            verify_url = f"{self.settings.public_base_url}/verify-email?token={raw_tok}"
            email_res = await self.email.send_verification_email(email, full_name, verify_url)
        else:
            await self.email.send_email_verified_pending_approval(email, full_name)
        if admin_email and app_url and rej_url:
            await self.email.send_admin_new_user_approval_email(
                admin_email, full_name, email, organization, phone, app_url, rej_url,
                stage_label="đã xác minh Gmail chính chủ (OTP)" if otp_verified else "đăng ký mới",
            )
        resp_data: Dict[str, Any] = {
            "ok": True,
            "user_id": user.id,
            "status": "PENDING_APPROVAL" if otp_verified else "PENDING_EMAIL",
            "message": (
                "Xác minh Gmail chính chủ thành công! Yêu cầu đăng ký đã được gửi tới Quản trị viên để phê duyệt."
                if otp_verified
                else "Đăng ký thành công. Vui lòng kiểm tra email để xác thực tài khoản."
            ),
            "email_delivery": email_res.get("mode"),
        }
        # Only expose dev tokens when running without SMTP in dev/test mode
        if not self.email.smtp_configured and self.settings.env != "production":
            resp_data["dev_verify_url"] = verify_url
            resp_data["dev_verify_token"] = raw_tok
            if app_url:
                resp_data["dev_admin_approve_url"] = app_url
                resp_data["dev_admin_reject_url"] = rej_url
                resp_data["dev_admin_approve_token"] = app_tok
        return web.json_response(resp_data, status=201)

    async def _verify_email_token_impl(self, raw_token: str, ip: str) -> Tuple[bool, str]:
        tok_hash = sha256_token(raw_token)
        with self.SessionLocal() as db:
            ev = db.query(EmailVerification).filter_by(token_hash=tok_hash, purpose="VERIFY_EMAIL").first()
            if not ev:
                return False, "Mã xác thực email không hợp lệ."
            if ev.used_at is not None:
                return False, "Mã xác thực này đã được sử dụng trước đó (không thể tái sử dụng)."
            if ev.expires_at < utcnow():
                return False, "Mã xác thực email đã hết hạn. Vui lòng yêu cầu gửi lại email xác thực."

            user = db.query(User).filter_by(id=ev.user_id).first()
            if not user:
                return False, "Tài khoản không tồn tại."

            ev.used_at = utcnow()
            user.email_verified_at = utcnow()
            if user.status == "PENDING_EMAIL":
                req_approval = bool(self._get_setting(db, "require_admin_approval", True))
                user.status = "PENDING_APPROVAL" if req_approval else "APPROVED"
            write_audit_log(db, "EMAIL_VERIFIED", user.id, user.email, "user", user.id, "SUCCESS", ip, {"new_status": user.status})
            u_email, u_name, u_status = user.email, user.full_name, user.status
            db.commit()

        await self.email.send_email_verified_pending_approval(u_email, u_name)
        if u_status == "PENDING_APPROVAL":
            return True, "Xác thực email thành công! Tài khoản của bạn hiện đang chờ Quản trị viên (Admin) phê duyệt."
        return True, "Xác thực email thành công! Bạn đã có thể đăng nhập và tải phần mềm."

    async def api_verify_email(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
            token = str(body.get("token") or "").strip()
        except Exception:
            token = request.query.get("token", "").strip()
        if not token:
            return _json_error("Thiếu token xác thực.")
        ok, msg = await self._verify_email_token_impl(token, _client_ip(request))
        return web.json_response({"ok": ok, "message": msg}, status=200 if ok else 400)

    async def api_resend_verification(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        ok_rl, retry = self.rate_limiter.check(f"resend:{ip}", 5, 300)
        if not ok_rl:
            return _json_error(f"Vui lòng đợi {retry} giây trước khi gửi lại email.", 429, "RATE_LIMITED")
        body = await request.json()
        try:
            email = validate_email(body.get("email", ""))
        except ValueError as ve:
            return _json_error(str(ve))

        with self.SessionLocal() as db:
            user = db.query(User).filter_by(email=email).first()
            if not user or user.status != "PENDING_EMAIL":
                return web.json_response({"ok": True, "message": "Nếu tài khoản chưa xác thực email, hệ thống đã gửi lại thư xác nhận."})
            # Invalidate previous unused tokens
            db.query(EmailVerification).filter_by(user_id=user.id, purpose="VERIFY_EMAIL", used_at=None).update({"used_at": utcnow()})
            raw_tok = generate_secure_token(32)
            db.add(EmailVerification(
                user_id=user.id,
                token_hash=sha256_token(raw_tok),
                purpose="VERIFY_EMAIL",
                expires_at=utcnow() + datetime.timedelta(hours=self.settings.email_verify_ttl_hours),
            ))
            u_name = user.full_name
            db.commit()

        verify_url = f"{self.settings.public_base_url}/verify-email?token={raw_tok}"
        await self.email.send_verification_email(email, u_name, verify_url)
        out = {"ok": True, "message": "Đã gửi lại email xác thực."}
        if not self.email.smtp_configured and self.settings.env != "production":
            out["dev_verify_token"] = raw_tok
        return web.json_response(out)

    async def api_login(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        ok_rl, retry = self.rate_limiter.check(f"login:{ip}", 12, 60)
        if not ok_rl:
            return _json_error(f"Đăng nhập quá nhiều lần. Vui lòng thử lại sau {retry} giây.", 429, "RATE_LIMITED")

        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")

        raw_email = str(body.get("email") or "").strip().lower()
        password = str(body.get("password") or "")
        mfa_code = str(body.get("mfa_code") or "").strip()
        client_type = str(body.get("client_type") or "WEB").upper()
        if client_type not in ("WEB", "DESKTOP"):
            client_type = "WEB"
        device_uid = str(body.get("device_uid") or "").strip()[:120]
        device_name = str(body.get("device_name") or "Windows PC").strip()[:150]
        os_info = str(body.get("os_info") or "").strip()[:150]
        app_version = str(body.get("app_version") or "").strip()[:36]

        with self.SessionLocal() as db:
            user = db.query(User).filter_by(email=raw_email).first()
            if not user or not verify_password(user.password_hash, password):
                write_audit_log(db, "LOGIN_FAILED", user.id if user else None, raw_email, "user", raw_email, "FAILED", ip, {"client": client_type})
                db.commit()
                return _json_error("Email hoặc mật khẩu không chính xác.", 401, "INVALID_CREDENTIALS")

            if user.status in ("SUSPENDED", "REVOKED", "REJECTED"):
                write_audit_log(db, "LOGIN_BLOCKED", user.id, user.email, "user", user.id, "DENIED", ip, {"status": user.status})
                db.commit()
                return _json_error(
                    f"Tài khoản đang ở trạng thái {user.status}. {user.rejection_reason or 'Vui lòng liên hệ Admin.'}",
                    403,
                    "ACCOUNT_BLOCKED",
                )

            if client_type == "DESKTOP" and not is_user_active(user.status):
                write_audit_log(db, "DESKTOP_LOGIN_UNAPPROVED", user.id, user.email, "user", user.id, "DENIED", ip, {"status": user.status})
                db.commit()
                return _json_error(
                    f"Tài khoản chưa được phê duyệt để sử dụng phần mềm Desktop (Trạng thái: {user.status}).",
                    403,
                    "NOT_APPROVED",
                )

            roles, perms = get_user_roles_and_permissions(db, user.id)
            mfa_verified = False
            set_trusted_cookie_uid: Optional[str] = None

            # MFA check: enforced whenever user.mfa_enabled is True (skipped on Desktop or trusted browser cookie)
            if user.mfa_enabled:
                if not user.mfa_secret_enc:
                    return _json_error("Tài khoản Super Admin chưa cấu hình MFA phía server.", 403, "MFA_NOT_CONFIGURED")
                trusted_cookie = request.cookies.get("qs_trusted_admin")
                if client_type == "DESKTOP" or verify_trusted_admin_token(self.settings, trusted_cookie, user.id):
                    mfa_verified = True
                else:
                    if not mfa_code:
                        return _json_error("Vui lòng nhập mã xác thực 2 bước (MFA 6 số) lần đầu trên thiết bị này.", 401, "MFA_REQUIRED", {"mfa_required": True})
                    secret_b32 = decrypt_secret(self.settings.secret_key, user.mfa_secret_enc)
                    if not verify_totp(secret_b32, mfa_code):
                        write_audit_log(db, "MFA_FAILED", user.id, user.email, "user", user.id, "FAILED", ip)
                        db.commit()
                        return _json_error("Mã xác thực MFA (6 số) không đúng hoặc đã hết hạn.", 401, "INVALID_MFA", {"mfa_required": True})
                    mfa_verified = True
                    set_trusted_cookie_uid = user.id

            # Device Activation & Limit Check for Desktop logins
            if client_type == "DESKTOP":
                if not device_uid:
                    return _json_error("Thiếu mã định danh thiết bị (device_uid).", 400, "MISSING_DEVICE_UID")
                dev = db.query(Device).filter_by(user_id=user.id, device_uid=device_uid).first()
                if dev:
                    if dev.status in ("LOCKED", "REVOKED"):
                        write_audit_log(db, "DEVICE_BLOCKED", user.id, user.email, "device", dev.id, "DENIED", ip, {"status": dev.status})
                        db.commit()
                        return _json_error(f"Thiết bị này đã bị {dev.status} bởi Quản trị viên.", 403, "DEVICE_BLOCKED")
                    dev.device_name = device_name or dev.device_name
                    dev.os_info = os_info or dev.os_info
                    dev.app_version = app_version or dev.app_version
                    dev.last_seen_at = utcnow()
                else:
                    active_count = db.query(Device).filter_by(user_id=user.id, status="ACTIVE").count()
                    if active_count >= max(1, int(user.max_devices or 2)):
                        write_audit_log(
                            db, "DEVICE_LIMIT_EXCEEDED", user.id, user.email, "user", user.id, "DENIED", ip,
                            {"active": active_count, "limit": user.max_devices},
                        )
                        db.commit()
                        return _json_error(
                            f"Tài khoản đã đạt giới hạn {user.max_devices} thiết bị kích hoạt. Liên hệ Admin hoặc thu hồi thiết bị cũ.",
                            403,
                            "DEVICE_LIMIT_EXCEEDED",
                        )
                    dev = Device(
                        user_id=user.id,
                        device_uid=device_uid,
                        device_name=device_name,
                        os_info=os_info,
                        app_version=app_version,
                        status="ACTIVE",
                    )
                    db.add(dev)

            # Create rotating refresh session
            raw_refresh = generate_secure_token(40)
            family_id = new_uuid()
            sess = UserSession(
                user_id=user.id,
                family_id=family_id,
                refresh_token_hash=sha256_token(raw_refresh),
                device_uid=device_uid or None,
                client_type=client_type,
                ip_address=ip,
                user_agent=(request.headers.get("User-Agent") or "")[:250],
                mfa_verified=mfa_verified,
                expires_at=utcnow() + datetime.timedelta(days=self.settings.jwt_refresh_ttl_days),
            )
            db.add(sess)
            user.last_active_at = utcnow()
            if app_version:
                user.current_app_version = app_version
            db.flush()

            access_tok = create_access_token(self.settings, user.id, sess.id, roles, mfa_verified=mfa_verified)
            write_audit_log(
                db, "LOGIN_SUCCESS", user.id, user.email, "session", sess.id, "SUCCESS", ip,
                {"client": client_type, "device_uid": device_uid, "mfa": mfa_verified},
            )
            user_info = {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "organization": user.organization,
                "status": user.status,
                "roles": roles,
                "permissions": sorted(perms),
                "max_devices": user.max_devices,
            }
            admin_notify_email = self._get_owner_admin_email(db) if (client_type == "DESKTOP" and "SUPER_ADMIN" not in roles) else None
            db.commit()

        if admin_notify_email:
            await self.email.send_admin_desktop_login_alert(
                admin_notify_email, user_info["full_name"], user_info["email"], device_name, os_info, app_version, ip
            )

        resp = web.json_response({
            "ok": True,
            "access_token": access_tok,
            "refresh_token": raw_refresh,
            "expires_in": self.settings.jwt_access_ttl_minutes * 60,
            "user": user_info,
        })
        resp.set_cookie(
            "qs_access_token",
            access_tok,
            httponly=True,
            samesite="Lax",
            secure=self.settings.cookie_secure,
            max_age=self.settings.jwt_access_ttl_minutes * 60,
            path="/",
        )
        if set_trusted_cookie_uid:
            resp.set_cookie(
                "qs_trusted_admin",
                create_trusted_admin_token(self.settings, set_trusted_cookie_uid, ttl_days=365),
                httponly=True,
                samesite="Lax",
                secure=self.settings.cookie_secure,
                max_age=365 * 86400,
                path="/",
            )
        return resp

    async def api_refresh(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        try:
            body = await request.json()
            raw_refresh = str(body.get("refresh_token") or "").strip()
        except Exception:
            return _json_error("Thiếu refresh_token.", 400)
        if not raw_refresh:
            return _json_error("Thiếu refresh_token.", 400)

        rhash = sha256_token(raw_refresh)
        with self.SessionLocal() as db:
            old_sess = db.query(UserSession).filter_by(refresh_token_hash=rhash).first()
            if not old_sess:
                return _json_error("Phiên đăng nhập không hợp lệ.", 401, "INVALID_REFRESH")

            # Refresh Token Reuse Detection: if an already-revoked token is replayed, revoke entire family!
            if old_sess.revoked_at is not None:
                db.query(UserSession).filter_by(family_id=old_sess.family_id, revoked_at=None).update({"revoked_at": utcnow()})
                write_audit_log(
                    db, "REFRESH_TOKEN_REUSE_DETECTED", old_sess.user_id, None, "session_family", old_sess.family_id, "DENIED", ip
                )
                db.commit()
                return _json_error("Phát hiện tái sử dụng token cũ. Toàn bộ phiên đã bị thu hồi để bảo vệ tài khoản.", 401, "TOKEN_REUSE")

            if old_sess.expires_at < utcnow():
                return _json_error("Phiên đăng nhập đã hết hạn.", 401, "SESSION_EXPIRED")

            user = db.query(User).filter_by(id=old_sess.user_id).first()
            if not user or user.status in ("SUSPENDED", "REVOKED", "REJECTED"):
                old_sess.revoked_at = utcnow()
                db.commit()
                return _json_error("Tài khoản đã bị khóa hoặc thu hồi quyền.", 403, "ACCOUNT_BLOCKED")

            if old_sess.device_uid:
                dev = db.query(Device).filter_by(user_id=user.id, device_uid=old_sess.device_uid).first()
                if dev and dev.status != "ACTIVE":
                    old_sess.revoked_at = utcnow()
                    db.commit()
                    return _json_error(f"Thiết bị đã bị {dev.status}.", 403, "DEVICE_BLOCKED")
                if dev:
                    dev.last_seen_at = utcnow()

            # Rotate refresh token
            old_sess.revoked_at = utcnow()
            new_raw_refresh = generate_secure_token(40)
            new_sess = UserSession(
                user_id=user.id,
                family_id=old_sess.family_id,
                refresh_token_hash=sha256_token(new_raw_refresh),
                device_uid=old_sess.device_uid,
                client_type=old_sess.client_type,
                ip_address=ip,
                user_agent=(request.headers.get("User-Agent") or "")[:250],
                mfa_verified=old_sess.mfa_verified,
                expires_at=utcnow() + datetime.timedelta(days=self.settings.jwt_refresh_ttl_days),
            )
            db.add(new_sess)
            user.last_active_at = utcnow()
            db.flush()

            roles, _perms = get_user_roles_and_permissions(db, user.id)
            access_tok = create_access_token(self.settings, user.id, new_sess.id, roles, mfa_verified=new_sess.mfa_verified)
            db.commit()

        return web.json_response({
            "ok": True,
            "access_token": access_tok,
            "refresh_token": new_raw_refresh,
            "expires_in": self.settings.jwt_access_ttl_minutes * 60,
        })

    async def api_logout(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            user, sess, _r, _p = self._authenticate(db, request)
            if sess:
                sess.revoked_at = utcnow()
                write_audit_log(db, "LOGOUT", user.id if user else None, user.email if user else None, "session", sess.id, "SUCCESS", _client_ip(request))
                db.commit()
        resp = web.json_response({"ok": True, "message": "Đã đăng xuất thành công."})
        resp.del_cookie("qs_access_token", path="/")
        return resp

    async def api_password_reset_request(self, request: web.Request) -> web.Response:
        body = await request.json()
        try:
            email = validate_email(body.get("email", ""))
        except ValueError as ve:
            return _json_error(str(ve))
        with self.SessionLocal() as db:
            user = db.query(User).filter_by(email=email).first()
            if not user:
                return _json_error(
                    "Email này chưa được đăng ký trong hệ thống. Vui lòng kiểm tra lại địa chỉ Email hoặc đăng ký tài khoản mới.",
                    404,
                    "EMAIL_NOT_FOUND",
                )
            raw_tok = generate_secure_token(32)
            db.add(EmailVerification(
                user_id=user.id,
                token_hash=sha256_token(raw_tok),
                purpose="RESET_PASSWORD",
                expires_at=utcnow() + datetime.timedelta(minutes=self.settings.password_reset_ttl_minutes),
            ))
            u_name = user.full_name
            db.commit()
        reset_url = f"{self.settings.public_base_url}/login?reset_token={raw_tok}"
        await self.email.send_password_reset(email, u_name, reset_url)
        out = {"ok": True, "message": "Đã gửi email khôi phục mật khẩu."}
        if not self.email.smtp_configured and self.settings.env != "production":
            out["dev_reset_token"] = raw_tok
        return web.json_response(out)

    async def api_password_reset_confirm(self, request: web.Request) -> web.Response:
        body = await request.json()
        raw_tok = str(body.get("token") or "").strip()
        new_pw = str(body.get("new_password") or "")
        try:
            validate_password_strength(new_pw)
        except ValueError as ve:
            return _json_error(str(ve))
        with self.SessionLocal() as db:
            ev = db.query(EmailVerification).filter_by(token_hash=sha256_token(raw_tok), purpose="RESET_PASSWORD").first()
            if not ev or ev.used_at is not None or ev.expires_at < utcnow():
                return _json_error("Mã khôi phục mật khẩu không hợp lệ hoặc đã hết hạn.", 400)
            user = db.query(User).filter_by(id=ev.user_id).first()
            if not user:
                return _json_error("Tài khoản không tồn tại.", 404)
            user.password_hash = hash_password(new_pw)
            ev.used_at = utcnow()
            # Revoke all active sessions after password reset
            db.query(UserSession).filter_by(user_id=user.id, revoked_at=None).update({"revoked_at": utcnow()})
            write_audit_log(db, "PASSWORD_RESET", user.id, user.email, "user", user.id, "SUCCESS", _client_ip(request))
            db.commit()
        return web.json_response({"ok": True, "message": "Đặt lại mật khẩu thành công. Vui lòng đăng nhập lại."})

    # =========================================================================
    # USER SELF-SERVICE (PROFILE, DEVICES, NOTIFICATIONS)
    # =========================================================================
    async def api_me(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            user, sess, roles, perms, err = self._require_auth(db, request, allow_unapproved=True)
            if err:
                return err
            devs = db.query(Device).filter_by(user_id=user.id).order_by(desc(Device.last_seen_at)).all()
            unread = (
                db.query(NotificationReceipt)
                .filter_by(user_id=user.id, read_at=None)
                .count()
            )
            return web.json_response({
                "ok": True,
                "user": {
                    "id": user.id,
                    "full_name": user.full_name,
                    "email": user.email,
                    "organization": user.organization,
                    "phone": user.phone,
                    "status": user.status,
                    "rejection_reason": user.rejection_reason,
                    "email_verified_at": fmt_dt(user.email_verified_at),
                    "mfa_enabled": user.mfa_enabled,
                    "max_devices": user.max_devices,
                    "current_app_version": user.current_app_version,
                    "roles": roles,
                    "permissions": sorted(perms),
                    "unread_notifications": unread,
                },
                "devices": [
                    {
                        "id": d.id,
                        "device_uid": d.device_uid,
                        "device_name": d.device_name,
                        "os_info": d.os_info,
                        "app_version": d.app_version,
                        "status": d.status,
                        "activated_at": fmt_dt(d.activated_at),
                        "last_seen_at": fmt_dt(d.last_seen_at),
                    }
                    for d in devs
                ],
            })

    async def api_me_notifications(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            user, _s, _r, _p, err = self._require_auth(db, request, allow_unapproved=True)
            if err:
                return err
            rows = (
                db.query(NotificationReceipt, Notification)
                .join(Notification, Notification.id == NotificationReceipt.notification_id)
                .filter(NotificationReceipt.user_id == user.id)
                .order_by(desc(Notification.created_at))
                .limit(50)
                .all()
            )
            items = [
                {
                    "receipt_id": rec.id,
                    "notification_id": n.id,
                    "title": n.title,
                    "body": n.body,
                    "notif_type": n.notif_type,
                    "priority": n.priority,
                    "created_at": fmt_dt(n.created_at),
                    "read_at": fmt_dt(rec.read_at),
                    "is_read": rec.read_at is not None,
                }
                for rec, n in rows
            ]
            return web.json_response({"ok": True, "notifications": items})

    async def api_mark_notification_read(self, request: web.Request) -> web.Response:
        nid = request.match_info["id"]
        with self.SessionLocal() as db:
            user, _s, _r, _p, err = self._require_auth(db, request, allow_unapproved=True)
            if err:
                return err
            rec = db.query(NotificationReceipt).filter_by(notification_id=nid, user_id=user.id).first()
            if rec and rec.read_at is None:
                rec.read_at = utcnow()
                db.commit()
        return web.json_response({"ok": True})

    # =========================================================================
    # PUBLIC RELEASES, PROTECTED SIGNED DOWNLOADS & DESKTOP AUTO-UPDATE
    # =========================================================================
    async def api_public_releases(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            rels = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter(SoftwareRelease.status == "PUBLISHED")
                .order_by(desc(SoftwareRelease.is_latest), desc(SoftwareRelease.published_at))
                .all()
            )
            return web.json_response({"ok": True, "releases": [self._serialize_release(r) for r in rels]})

    async def api_request_download(self, request: web.Request) -> web.Response:
        rel_id = request.match_info["release_id"]
        source = request.query.get("source", "WEB").upper()
        if source not in ("WEB", "DESKTOP_UPDATER"):
            source = "WEB"
        with self.SessionLocal() as db:
            user, _sess, _roles, _perms, err = self._require_perm(db, request, "software.download")
            if err:
                return err
            rel = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files))
                .filter_by(id=rel_id, status="PUBLISHED")
                .first()
            )
            if not rel or not rel.files:
                return _json_error("Phiên bản không tồn tại hoặc chưa được phát hành chính thức.", 404, "RELEASE_NOT_FOUND")
            # Web download ưu tiên bộ cài 1 file SETUP_EXE, sau đó tới PORTABLE_ZIP (không trả gói DELTA_ZIP cho người cài mới)
            rfile = (
                next((f for f in rel.files if (f.file_type or "").upper() == "SETUP_EXE"), None)
                or next((f for f in rel.files if (f.file_type or "").upper() == "PORTABLE_ZIP"), None)
                or rel.files[0]
            )
            signed_tok = create_signed_download_token(self.settings, user.id, rel.id, rfile.id, source=source)
            dl_url = f"{self.settings.public_base_url}/api/downloads/file/{signed_tok}"
            return web.json_response({
                "ok": True,
                "download_url": dl_url,
                "expires_in_seconds": self.settings.signed_download_ttl_seconds,
                "filename": rfile.filename,
                "file_size_bytes": rfile.file_size_bytes,
                "sha256_hex": rfile.sha256_hex,
                "is_signed": rfile.is_signed,
                "version": rel.version,
            })

    async def api_download_file(self, request: web.Request) -> web.StreamResponse:
        tok = request.match_info["token"]
        data = verify_signed_download_token(self.settings, tok)
        if not data:
            return _json_error("Đường dẫn tải xuống không hợp lệ hoặc đã hết hạn.", 403, "INVALID_DOWNLOAD_TOKEN")

        with self.SessionLocal() as db:
            user = db.query(User).filter_by(id=data["u"]).first()
            if not user or not is_user_active(user.status):
                return _json_error("Tài khoản không có quyền tải bộ cài.", 403, "ACCOUNT_NOT_APPROVED")
            rel = db.query(SoftwareRelease).filter_by(id=data["r"], status="PUBLISHED").first()
            rfile = db.query(ReleaseFile).filter_by(id=data["f"], release_id=data["r"]).first()
            if not rel or not rfile:
                return _json_error("Bộ cài không còn khả dụng hoặc phiên bản đã bị thu hồi.", 404, "FILE_UNAVAILABLE")

            is_external_cdn = str(rfile.storage_key or "").startswith(("http://", "https://"))
            file_path = None
            if not is_external_cdn:
                try:
                    file_path = self.storage.resolve_path(rfile.storage_key)
                except FileNotFoundError:
                    return _json_error("Không tìm thấy tệp trên kho lưu trữ.", 404, "FILE_MISSING")

            ip = _client_ip(request)
            ua = (request.headers.get("User-Agent") or "")[:250]
            db.add(DownloadLog(
                user_id=user.id,
                release_id=rel.id,
                release_file_id=rfile.id,
                source=str(data.get("s") or "WEB"),
                ip_address=ip,
                user_agent=ua,
            ))
            write_audit_log(
                db, "SOFTWARE_DOWNLOAD", user.id, user.email, "release", rel.version, "SUCCESS", ip,
                {"filename": rfile.filename, "source": data.get("s", "WEB"), "cdn": is_external_cdn},
            )
            fname = rfile.filename
            fsize = int(rfile.file_size_bytes or 0) if is_external_cdn else file_path.stat().st_size
            fsha = rfile.sha256_hex
            external_url = rfile.storage_key if is_external_cdn else None
            db.commit()

        if external_url:
            raise web.HTTPFound(location=external_url)

        resp = web.StreamResponse(
            status=200,
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Disposition": f'attachment; filename="{fname}"',
                "Content-Length": str(fsize),
                "X-Checksum-SHA256": fsha,
            },
        )
        await resp.prepare(request)
        with file_path.open("rb") as fh:
            while True:
                chunk = fh.read(512 * 1024)
                if not chunk:
                    break
                await resp.write(chunk)
        await resp.write_eof()
        return resp

    async def api_desktop_check_update(self, request: web.Request) -> web.Response:
        current_ver = request.query.get("current_version", "1.0.0").strip()
        device_uid = request.query.get("device_uid", "").strip()
        with self.SessionLocal() as db:
            user, sess, roles, _perms, err = self._require_auth(db, request, allow_unapproved=False)
            if err:
                return err
            user.last_active_at = utcnow()
            if current_ver:
                user.current_app_version = current_ver
            if device_uid:
                dev = db.query(Device).filter_by(user_id=user.id, device_uid=device_uid).first()
                if dev:
                    if dev.status != "ACTIVE":
                        return _json_error(f"Thiết bị đã bị {dev.status}.", 403, "DEVICE_BLOCKED")
                    dev.app_version = current_ver
                    dev.last_seen_at = utcnow()

            latest = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter_by(status="PUBLISHED", is_latest=True)
                .first()
            )
            unread_cnt = db.query(NotificationReceipt).filter_by(user_id=user.id, read_at=None).count()
            db.commit()

            auto_upd_on = bool(self._get_setting(db, "auto_update_enabled", True))
            global_min_ver = str(self._get_setting(db, "min_required_version", "") or "").strip()
            check_interval_h = int(self._get_setting(db, "auto_update_check_interval_hours", 12) or 12)
            # Chỉ yêu cầu Admin phê duyệt khi đăng ký & tải phần mềm lần đầu;
            # người dùng đã được duyệt được tự động cập nhật phiên bản mới ngay (không phải chờ duyệt lại).
            require_approval = bool(self._get_setting(db, "require_update_approval", False))

            if not auto_upd_on or not latest or not latest.files:
                return web.json_response({
                    "ok": True,
                    "update_available": False,
                    "auto_update_enabled": auto_upd_on,
                    "check_interval_hours": check_interval_h,
                    "current_version": current_ver,
                    "unread_notifications": unread_cnt,
                })

            has_update = parse_semver(latest.version) > parse_semver(current_ver)
            is_mandatory = bool(latest.is_mandatory)
            if latest.min_supported_version and parse_semver(current_ver) < parse_semver(latest.min_supported_version):
                is_mandatory = True
            if global_min_ver and parse_semver(current_ver) < parse_semver(global_min_ver):
                is_mandatory = True

            is_super = "SUPER_ADMIN" in roles
            upd_req_status = "APPROVED" if (is_super or not require_approval) else "NONE"
            upd_req_id = None
            if has_update and not is_super and require_approval:
                existing_req = (
                    db.query(UpdateRequest)
                    .filter_by(user_id=user.id, release_id=latest.id)
                    .order_by(desc(UpdateRequest.created_at))
                    .first()
                )
                if existing_req:
                    upd_req_status = existing_req.status
                    upd_req_id = existing_req.id

            # Chọn file đầy đủ (ưu tiên PORTABLE_ZIP hoặc SETUP_EXE) và file Delta Update (DELTA_ZIP) nếu có
            delta_file = next((f for f in latest.files if (f.file_type or "").upper() == "DELTA_ZIP"), None)
            portable_file = next((f for f in latest.files if (f.file_type or "").upper() == "PORTABLE_ZIP"), None)
            setup_file = next((f for f in latest.files if (f.file_type or "").upper() == "SETUP_EXE"), None)
            rfile = portable_file or setup_file or latest.files[0]

            can_download_now = has_update and (upd_req_status == "APPROVED")
            signed_tok = (
                create_signed_download_token(self.settings, user.id, latest.id, rfile.id, source="DESKTOP_UPDATER")
                if can_download_now
                else None
            )
            delta_tok = (
                create_signed_download_token(self.settings, user.id, latest.id, delta_file.id, source="DESKTOP_DELTA_UPDATER")
                if (can_download_now and delta_file is not None)
                else None
            )
            return web.json_response({
                "ok": True,
                "update_available": has_update,
                "current_version": current_ver,
                "latest_version": latest.version,
                "build_number": latest.build_number,
                "published_at": fmt_dt(latest.published_at),
                "is_mandatory": is_mandatory,
                "release_id": latest.id,
                "update_approval_required": (not is_super) and require_approval,
                "update_request_status": upd_req_status,
                "update_request_id": upd_req_id,
                "download_url": f"{self.settings.public_base_url}/api/downloads/file/{signed_tok}" if signed_tok else None,
                "filename": rfile.filename,
                "file_size_bytes": rfile.file_size_bytes,
                "sha256_hex": rfile.sha256_hex,
                "file_type": rfile.file_type,
                "delta_available": bool(delta_tok and delta_file),
                "delta_download_url": f"{self.settings.public_base_url}/api/downloads/file/{delta_tok}" if delta_tok else None,
                "delta_filename": delta_file.filename if delta_file else None,
                "delta_file_size_bytes": delta_file.file_size_bytes if delta_file else 0,
                "delta_sha256_hex": delta_file.sha256_hex if delta_file else None,
                "is_signed": rfile.is_signed,
                "notes": self._serialize_release(latest)["notes"],
                "unread_notifications": unread_cnt,
            })

    async def api_desktop_request_update(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        try:
            body = await request.json()
        except Exception:
            body = {}
        current_ver = str(body.get("current_version") or "15.0.0").strip()
        device_uid = str(body.get("device_uid") or "").strip()[:120]
        device_name = str(body.get("device_name") or "Windows PC").strip()[:150]

        email_payload = None
        with self.SessionLocal() as db:
            user, _s, roles, _p, err = self._require_auth(db, request, allow_unapproved=False)
            if err:
                return err
            latest = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files))
                .filter_by(status="PUBLISHED", is_latest=True)
                .first()
            )
            if not latest or not latest.files:
                return _json_error("Chưa có phiên bản mới nào được phát hành.", 404)

            is_super = "SUPER_ADMIN" in roles
            rfile = latest.files[0]
            if is_super:
                signed_tok = create_signed_download_token(self.settings, user.id, latest.id, rfile.id, source="DESKTOP_UPDATER")
                return web.json_response({
                    "ok": True,
                    "status": "APPROVED",
                    "download_url": f"{self.settings.public_base_url}/api/downloads/file/{signed_tok}",
                    "sha256_hex": rfile.sha256_hex,
                    "message": "Tài khoản Super Admin được phép cập nhật trực tiếp ngay lập tức.",
                })

            existing = (
                db.query(UpdateRequest)
                .filter_by(user_id=user.id, release_id=latest.id)
                .order_by(desc(UpdateRequest.created_at))
                .first()
            )
            if existing and existing.status == "APPROVED":
                signed_tok = create_signed_download_token(self.settings, user.id, latest.id, rfile.id, source="DESKTOP_UPDATER")
                return web.json_response({
                    "ok": True,
                    "request_id": existing.id,
                    "status": "APPROVED",
                    "download_url": f"{self.settings.public_base_url}/api/downloads/file/{signed_tok}",
                    "sha256_hex": rfile.sha256_hex,
                    "message": "Yêu cầu cập nhật đã được Admin phê duyệt!",
                })

            if existing and existing.status == "PENDING":
                req_obj = existing
            else:
                req_obj = UpdateRequest(
                    user_id=user.id,
                    release_id=latest.id,
                    device_uid=device_uid,
                    device_name=device_name,
                    from_version=current_ver,
                    to_version=latest.version,
                    status="PENDING",
                )
                db.add(req_obj)
                db.flush()

            admin_email = self._get_owner_admin_email(db)
            if admin_email:
                app_url, rej_url, _, _ = self._create_admin_update_action_links(db, user.id, req_obj.id)
                email_payload = (
                    admin_email, user.full_name, user.email, current_ver, latest.version, device_name, app_url, rej_url
                )
            write_audit_log(
                db, "UPDATE_REQUESTED", user.id, user.email, "update_request", req_obj.id, "SUCCESS", ip,
                {"from_version": current_ver, "to_version": latest.version, "device": device_name},
            )
            req_id = req_obj.id
            db.commit()

        if email_payload:
            await self.email.send_admin_update_request_approval(*email_payload)

        return web.json_response({
            "ok": True,
            "request_id": req_id,
            "status": "PENDING",
            "message": "Đã gửi yêu cầu cập nhật đến Quản trị viên. Khi Admin phê duyệt, phần mềm sẽ tự động cập nhật.",
        })

    async def api_desktop_update_completed(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        new_ver = str(body.get("version") or "").strip()
        device_uid = str(body.get("device_uid") or "").strip()
        with self.SessionLocal() as db:
            user, _s, _r, _p, err = self._require_auth(db, request, allow_unapproved=False)
            if err:
                return err
            if new_ver:
                user.current_app_version = new_ver
            if device_uid:
                dev = db.query(Device).filter_by(user_id=user.id, device_uid=device_uid).first()
                if dev and new_ver:
                    dev.app_version = new_ver
            db.query(UpdateRequest).filter(
                UpdateRequest.user_id == user.id,
                UpdateRequest.status == "APPROVED",
            ).update({"status": "COMPLETED", "completed_at": utcnow()}, synchronize_session=False)
            db.commit()
        return web.json_response({"ok": True})

    async def api_me_change_password(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")
        old_pw = str(body.get("old_password") or "")
        new_pw = str(body.get("new_password") or "")
        try:
            validate_password_strength(new_pw)
        except ValueError as ve:
            return _json_error(str(ve))
        with self.SessionLocal() as db:
            user, _s, _r, _p, err = self._require_auth(db, request, allow_unapproved=True)
            if err:
                return err
            if not verify_password(user.password_hash, old_pw):
                return _json_error("Mật khẩu cũ không chính xác.", 400)
            user.password_hash = hash_password(new_pw)
            write_audit_log(db, "PASSWORD_CHANGED", user.id, user.email, "user", user.id, "SUCCESS", ip)
            db.commit()
        return web.json_response({"ok": True, "message": "Đã đổi mật khẩu đồng bộ thành công."})

    async def api_admin_list_update_requests(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "users.approve", super_admin_only=True)
            if err:
                return err
            rows = db.query(UpdateRequest).order_by(desc(UpdateRequest.created_at)).limit(100).all()
            uids = {r.user_id for r in rows}
            umap = {u.id: u for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
            data = []
            for r in rows:
                u = umap.get(r.user_id)
                data.append({
                    "id": r.id,
                    "user_email": u.email if u else "",
                    "user_name": u.full_name if u else "",
                    "device_name": r.device_name,
                    "from_version": r.from_version,
                    "to_version": r.to_version,
                    "status": r.status,
                    "decided_by": r.decided_by or "",
                    "created_at": fmt_dt(r.created_at),
                    "decided_at": fmt_dt(r.decided_at),
                })
            return web.json_response({"ok": True, "requests": data})

    async def api_admin_decide_update_request(self, request: web.Request) -> web.Response:
        ip = _client_ip(request)
        req_id = request.match_info["id"]
        decision = request.match_info["decision"].lower()
        if decision not in ("approve", "reject"):
            return _json_error("Hành động không hợp lệ.")
        send_mail = None
        with self.SessionLocal() as db:
            admin, _s, _r, _p, err = self._require_perm(db, request, "users.approve", super_admin_only=True)
            if err:
                return err
            req_obj = db.query(UpdateRequest).filter_by(id=req_id).first()
            if not req_obj:
                return _json_error("Không tìm thấy yêu cầu cập nhật.", 404)
            target = db.query(User).filter_by(id=req_obj.user_id).first()
            req_obj.status = "APPROVED" if decision == "approve" else "REJECTED"
            req_obj.decided_by = admin.email
            req_obj.decided_at = utcnow()
            if decision == "approve" and target:
                notif = Notification(
                    title=f"Đã phê duyệt cập nhật phiên bản v{req_obj.to_version}",
                    body=f"Quản trị viên đã phê duyệt yêu cầu cập nhật lên v{req_obj.to_version}. Phần mềm sẽ tự động cập nhật ngay.",
                    notif_type="NEW_VERSION",
                    priority="HIGH",
                    target_scope="APPROVED",
                    channels="DESKTOP,EMAIL",
                    sent_count=1,
                    created_by=admin.id,
                )
                db.add(notif)
                db.flush()
                db.add(NotificationReceipt(notification_id=notif.id, user_id=target.id, email_status="SENT", email_sent_at=utcnow()))
                send_mail = (target.email, target.full_name, req_obj.to_version)
            write_audit_log(
                db,
                f"UPDATE_REQUEST_{req_obj.status}",
                admin.id,
                admin.email,
                "update_request",
                req_obj.id,
                "SUCCESS",
                ip,
                {"to_version": req_obj.to_version, "user": target.email if target else ""},
            )
            db.commit()
        if send_mail:
            await self.email.send_user_update_approved(*send_mail)
        return web.json_response({"ok": True, "status": "APPROVED" if decision == "approve" else "REJECTED"})

    # =========================================================================
    # SUPPORT TICKETS (PUBLIC & AUTHENTICATED)
    # =========================================================================
    async def api_create_ticket(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            return _json_error("Dữ liệu JSON không hợp lệ.")
        name = str(body.get("requester_name") or "").strip()
        subject = str(body.get("subject") or "").strip()
        message = str(body.get("message") or "").strip()
        category = str(body.get("category") or "TECHNICAL").upper()
        try:
            email = validate_email(body.get("requester_email", ""))
        except ValueError as ve:
            return _json_error(str(ve))
        if len(name) < 2 or len(subject) < 3 or len(message) < 5:
            return _json_error("Vui lòng nhập đầy đủ Họ tên, Tiêu đề và Nội dung hỗ trợ.")

        with self.SessionLocal() as db:
            user, _s, _r, _p = self._authenticate(db, request)
            t = SupportTicket(
                user_id=user.id if user else None,
                requester_name=name,
                requester_email=email,
                category=category,
                subject=subject,
                message=message,
                status="OPEN",
            )
            db.add(t)
            db.flush()
            write_audit_log(db, "SUPPORT_TICKET_CREATED", user.id if user else None, email, "ticket", t.id, "SUCCESS", _client_ip(request))
            tid = t.id
            admin_email = self._get_owner_admin_email(db)
            db.commit()
        if admin_email:
            try:
                admin_portal_url = f"{self.settings.public_base_url.rstrip('/')}/admin"
                await self.email.send_admin_support_ticket_alert(
                    admin_email=admin_email,
                    ticket_id=tid,
                    requester_name=name,
                    requester_email=email,
                    category=category,
                    subject=subject,
                    message=message,
                    admin_portal_url=admin_portal_url,
                )
            except Exception as exc:
                logger.warning("Failed to send support ticket alert email to admin: %s", exc)
        return web.json_response({"ok": True, "ticket_id": tid, "message": "Đã gửi yêu cầu hỗ trợ tới đội ngũ kỹ thuật."}, status=201)

    # =========================================================================
    # ADMIN MANAGEMENT PORTAL APIs (STRICT BACKEND RBAC)
    # =========================================================================
    async def api_admin_dashboard(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            user, _s, roles, perms, err = self._require_perm(db, request, "users.view")
            if err:
                return err

            total_users = db.query(func.count(User.id)).scalar() or 0
            pending_approval = db.query(func.count(User.id)).filter(User.status == "PENDING_APPROVAL").scalar() or 0
            pending_email = db.query(func.count(User.id)).filter(User.status == "PENDING_EMAIL").scalar() or 0
            active_users = db.query(func.count(User.id)).filter(User.status.in_(ACTIVE_USER_STATUSES)).scalar() or 0
            locked_users = db.query(func.count(User.id)).filter(User.status.in_(["SUSPENDED", "REVOKED"])).scalar() or 0
            total_downloads = db.query(func.count(DownloadLog.id)).scalar() or 0
            active_devices = db.query(func.count(Device.id)).filter(Device.status == "ACTIVE").scalar() or 0

            latest_rel = (
                db.query(SoftwareRelease)
                .filter_by(status="PUBLISHED", is_latest=True)
                .first()
            )
            latest_ver = latest_rel.version if latest_rel else None
            outdated_users = 0
            if latest_ver:
                for (u_ver,) in db.query(User.current_app_version).filter(User.status.in_(ACTIVE_USER_STATUSES), User.current_app_version.isnot(None)).all():
                    if u_ver and parse_semver(u_ver) < parse_semver(latest_ver):
                        outdated_users += 1

            recent_releases = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .order_by(desc(SoftwareRelease.created_at))
                .limit(6)
                .all()
            )
            recent_audits = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(15).all()
            open_tickets = db.query(func.count(SupportTicket.id)).filter(SupportTicket.status.in_(["OPEN", "IN_PROGRESS"])).scalar() or 0

            return web.json_response({
                "ok": True,
                "admin": {"email": user.email, "full_name": user.full_name, "roles": roles, "permissions": sorted(perms)},
                "metrics": {
                    "total_users": total_users,
                    "pending_approval": pending_approval,
                    "pending_email": pending_email,
                    "active_users": active_users,
                    "locked_users": locked_users,
                    "total_downloads": total_downloads,
                    "active_devices": active_devices,
                    "latest_version": latest_ver or "Chưa phát hành",
                    "outdated_users": outdated_users,
                    "open_tickets": open_tickets,
                    "smtp_configured": self.email.smtp_configured,
                },
                "recent_releases": [self._serialize_release(r) for r in recent_releases],
                "recent_audits": [
                    {
                        "id": a.id,
                        "actor_email": a.actor_email,
                        "action": a.action,
                        "target_type": a.target_type,
                        "target_id": a.target_id,
                        "result": a.result,
                        "ip_address": a.ip_address,
                        "created_at": fmt_dt(a.created_at),
                    }
                    for a in recent_audits
                ],
            })

    async def api_admin_users_list(self, request: web.Request) -> web.Response:
        q = request.query.get("q", "").strip().lower()
        status_f = request.query.get("status", "").strip().upper()
        page = max(1, int(request.query.get("page", "1") or 1))
        page_size = min(100, max(5, int(request.query.get("page_size", "25") or 25)))

        with self.SessionLocal() as db:
            _u, _s, _r, _p, err = self._require_perm(db, request, "users.view")
            if err:
                return err

            qry = db.query(User)
            if status_f and status_f != "ALL":
                qry = qry.filter(User.status == status_f)
            if q:
                like = f"%{q}%"
                qry = qry.filter(
                    func.lower(User.full_name).like(like)
                    | func.lower(User.email).like(like)
                    | func.lower(func.coalesce(User.organization, "")).like(like)
                )
            total = qry.count()
            rows = qry.order_by(desc(User.created_at)).offset((page - 1) * page_size).limit(page_size).all()

            items = []
            for idx, u in enumerate(rows, (page - 1) * page_size + 1):
                uroles, _ = get_user_roles_and_permissions(db, u.id)
                dev_cnt = db.query(func.count(Device.id)).filter_by(user_id=u.id, status="ACTIVE").scalar() or 0
                items.append({
                    "stt": idx,
                    "id": u.id,
                    "full_name": u.full_name,
                    "email": u.email,
                    "organization": u.organization or "",
                    "phone": u.phone or "",
                    "created_at": fmt_dt(u.created_at),
                    "email_verified": u.email_verified_at is not None,
                    "status": u.status,
                    "rejection_reason": u.rejection_reason or "",
                    "roles": uroles,
                    "current_app_version": u.current_app_version or "—",
                    "device_count": dev_cnt,
                    "max_devices": u.max_devices,
                    "last_active_at": fmt_dt(u.last_active_at) or "—",
                })
            return web.json_response({"ok": True, "total": total, "page": page, "page_size": page_size, "users": items})

    async def api_admin_users_export_csv(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "users.view")
            if err:
                return err
            rows = db.query(User).order_by(desc(User.created_at)).all()
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["STT", "Họ và tên", "Email", "Đơn vị", "Ngày đăng ký", "Trạng thái Email", "Trạng thái duyệt", "Vai trò", "Phiên bản", "Lần hoạt động cuối"])
            for idx, u in enumerate(rows, 1):
                uroles, _ = get_user_roles_and_permissions(db, u.id)
                writer.writerow([
                    idx, u.full_name, u.email, u.organization or "", fmt_dt(u.created_at),
                    "Đã xác thực" if u.email_verified_at else "Chưa xác thực", u.status,
                    ",".join(uroles), u.current_app_version or "", fmt_dt(u.last_active_at) or "",
                ])
            write_audit_log(db, "EXPORT_USERS_CSV", actor.id, actor.email, "users", "all", "SUCCESS", _client_ip(request))
            db.commit()
        return web.Response(
            body=("\ufeff" + buf.getvalue()).encode("utf-8"),
            headers={
                "Content-Type": "text/csv; charset=utf-8",
                "Content-Disposition": 'attachment; filename="qs_users_report.csv"',
            },
        )

    async def api_admin_approve_user(self, request: web.Request) -> web.Response:
        uid = request.match_info["id"]
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "users.approve")
            if err:
                return err
            target = db.query(User).filter_by(id=uid).first()
            if not target:
                return _json_error("Không tìm thấy tài khoản.", 404)
            target.status = "APPROVED"
            target.rejection_reason = None
            target.approved_by = actor.id
            target.approved_at = utcnow()
            write_audit_log(db, "USER_APPROVED", actor.id, actor.email, "user", target.id, "SUCCESS", _client_ip(request), {"email": target.email})
            t_email, t_name = target.email, target.full_name
            db.commit()
        await self.email.send_account_approved(t_email, t_name, f"{self.settings.public_base_url}/download")
        return web.json_response({"ok": True, "status": "APPROVED", "message": f"Đã phê duyệt tài khoản {t_email}."})

    async def api_admin_reject_user(self, request: web.Request) -> web.Response:
        uid = request.match_info["id"]
        body = await request.json()
        reason = str(body.get("reason") or "").strip()
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "users.approve")
            if err:
                return err
            target = db.query(User).filter_by(id=uid).first()
            if not target:
                return _json_error("Không tìm thấy tài khoản.", 404)
            t_roles, _ = get_user_roles_and_permissions(db, target.id)
            if "SUPER_ADMIN" in t_roles:
                return _json_error("Không thể từ chối tài khoản Super Admin.", 403)
            target.status = "REJECTED"
            target.rejection_reason = reason
            write_audit_log(db, "USER_REJECTED", actor.id, actor.email, "user", target.id, "SUCCESS", _client_ip(request), {"reason": reason})
            t_email, t_name = target.email, target.full_name
            db.commit()
        await self.email.send_account_rejected(t_email, t_name, reason)
        return web.json_response({"ok": True, "status": "REJECTED", "message": f"Đã từ chối tài khoản {t_email}."})

    async def api_admin_change_user_status(self, request: web.Request) -> web.Response:
        uid = request.match_info["id"]
        body = await request.json()
        new_status = str(body.get("status") or "").upper()
        reason = str(body.get("reason") or "").strip()
        if new_status not in ("APPROVED", "SUSPENDED", "REVOKED"):
            return _json_error("Trạng thái không hợp lệ (chỉ hỗ trợ APPROVED, SUSPENDED, REVOKED).")

        with self.SessionLocal() as db:
            actor, _s, actor_roles, _p, err = self._require_perm(db, request, "users.lock")
            if err:
                return err
            target = db.query(User).filter_by(id=uid).first()
            if not target:
                return _json_error("Không tìm thấy tài khoản.", 404)
            t_roles, _ = get_user_roles_and_permissions(db, target.id)
            if "SUPER_ADMIN" in t_roles and new_status != "APPROVED":
                if count_super_admins(db) <= 1:
                    return _json_error("Không được phép khóa hoặc thu hồi tài khoản Super Admin cuối cùng.", 403, "LAST_SUPER_ADMIN")
                if "SUPER_ADMIN" not in actor_roles:
                    return _json_error("Chỉ Super Admin mới được thay đổi trạng thái Super Admin khác.", 403)

            old_st = target.status
            target.status = new_status
            if reason:
                target.rejection_reason = reason
            if new_status in ("SUSPENDED", "REVOKED"):
                db.query(UserSession).filter_by(user_id=target.id, revoked_at=None).update({"revoked_at": utcnow()})
                db.query(Device).filter_by(user_id=target.id, status="ACTIVE").update({"status": "LOCKED" if new_status == "SUSPENDED" else "REVOKED"})
            write_audit_log(
                db, f"USER_STATUS_{new_status}", actor.id, actor.email, "user", target.id, "SUCCESS", _client_ip(request),
                {"from": old_st, "to": new_status, "reason": reason},
            )
            t_email, t_name = target.email, target.full_name
            db.commit()

        if new_status in ("SUSPENDED", "REVOKED"):
            await self.email.send_account_locked(t_email, t_name, new_status, reason)
        elif new_status == "APPROVED":
            await self.email.send_account_approved(t_email, t_name, f"{self.settings.public_base_url}/download")
        return web.json_response({"ok": True, "status": new_status})

    async def api_admin_set_user_role(self, request: web.Request) -> web.Response:
        uid = request.match_info["id"]
        body = await request.json()
        role_code = str(body.get("role_code") or "").upper()
        max_devices = body.get("max_devices")
        if role_code not in ("SUPER_ADMIN", "ADMIN", "SUPPORT", "USER"):
            return _json_error("Vai trò không hợp lệ.")

        with self.SessionLocal() as db:
            # STRICT: Only SUPER_ADMIN can assign/change roles (prevents Admin self-escalation!)
            actor, _s, _roles, _p, err = self._require_perm(db, request, "roles.manage", super_admin_only=True)
            if err:
                return err
            target = db.query(User).filter_by(id=uid).first()
            if not target:
                return _json_error("Không tìm thấy tài khoản.", 404)
            t_roles, _ = get_user_roles_and_permissions(db, target.id)
            # Chính sách 1 Admin duy nhất: chỉ chủ sở hữu là SUPER_ADMIN, mọi tài khoản khác đều là USER
            if "SUPER_ADMIN" not in t_roles and role_code != "USER":
                write_audit_log(
                    db, "NON_USER_ROLE_BLOCKED", actor.id, actor.email, "user", target.id, "DENIED", _client_ip(request),
                    {"target_email": target.email, "attempted_role": role_code},
                )
                db.commit()
                return _json_error(
                    "Hệ thống chỉ cho phép duy nhất 1 tài khoản Admin chủ sở hữu; mọi tài khoản khác chỉ là USER.",
                    403,
                    "SINGLE_SUPER_ADMIN_POLICY",
                )
            if "SUPER_ADMIN" in t_roles and role_code != "SUPER_ADMIN" and count_super_admins(db) <= 1:
                return _json_error("Không thể hạ quyền tài khoản Super Admin cuối cùng.", 403, "LAST_SUPER_ADMIN")

            role_obj = db.query(Role).filter_by(code=role_code).first()
            if not role_obj:
                return _json_error("Vai trò chưa tồn tại trong CSDL.", 400)
            db.query(UserRole).filter_by(user_id=target.id).delete()
            db.add(UserRole(user_id=target.id, role_id=role_obj.id, assigned_by=actor.id))
            if max_devices is not None:
                target.max_devices = max(1, min(50, int(max_devices)))
            write_audit_log(
                db, "ROLE_CHANGED", actor.id, actor.email, "user", target.id, "SUCCESS", _client_ip(request),
                {"email": target.email, "old_roles": t_roles, "new_role": role_code},
            )
            db.commit()
        return web.json_response({"ok": True, "role": role_code})

    async def api_admin_reset_user_devices(self, request: web.Request) -> web.Response:
        uid = request.match_info["id"]
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "devices.manage")
            if err:
                return err
            db.query(Device).filter_by(user_id=uid).update({"status": "REVOKED"})
            db.query(UserSession).filter_by(user_id=uid, revoked_at=None).update({"revoked_at": utcnow()})
            write_audit_log(db, "USER_DEVICES_RESET", actor.id, actor.email, "user", uid, "SUCCESS", _client_ip(request))
            db.commit()
        return web.json_response({"ok": True, "message": "Đã đặt lại toàn bộ thiết bị kích hoạt và đăng xuất các phiên cũ."})

    async def api_admin_devices_list(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "devices.manage")
            if err:
                return err
            rows = (
                db.query(Device, User)
                .join(User, User.id == Device.user_id)
                .order_by(desc(Device.last_seen_at))
                .limit(200)
                .all()
            )
            return web.json_response({
                "ok": True,
                "devices": [
                    {
                        "id": d.id,
                        "user_id": u.id,
                        "user_name": u.full_name,
                        "user_email": u.email,
                        "device_uid": d.device_uid,
                        "device_name": d.device_name,
                        "os_info": d.os_info,
                        "app_version": d.app_version,
                        "status": d.status,
                        "activated_at": fmt_dt(d.activated_at),
                        "last_seen_at": fmt_dt(d.last_seen_at),
                    }
                    for d, u in rows
                ],
            })

    async def api_admin_device_status(self, request: web.Request) -> web.Response:
        did = request.match_info["id"]
        body = await request.json()
        new_st = str(body.get("status") or "").upper()
        if new_st not in ("ACTIVE", "LOCKED", "REVOKED"):
            return _json_error("Trạng thái thiết bị không hợp lệ.")
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "devices.manage")
            if err:
                return err
            dev = db.query(Device).filter_by(id=did).first()
            if not dev:
                return _json_error("Không tìm thấy thiết bị.", 404)
            dev.status = new_st
            if new_st in ("LOCKED", "REVOKED"):
                db.query(UserSession).filter_by(user_id=dev.user_id, device_uid=dev.device_uid, revoked_at=None).update({"revoked_at": utcnow()})
            write_audit_log(db, f"DEVICE_{new_st}", actor.id, actor.email, "device", dev.id, "SUCCESS", _client_ip(request), {"device_uid": dev.device_uid})
            db.commit()
        return web.json_response({"ok": True, "status": new_st})

    # =========================================================================
    # SOFTWARE RELEASE CENTER & CI/CD UPLOAD APIs
    # =========================================================================
    async def api_admin_releases_list(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "releases.view")
            if err:
                return err
            rels = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .order_by(desc(SoftwareRelease.created_at))
                .all()
            )
            dl_counts = dict(db.query(DownloadLog.release_id, func.count(DownloadLog.id)).group_by(DownloadLog.release_id).all())
            ver_users = dict(
                db.query(User.current_app_version, func.count(User.id))
                .filter(User.current_app_version.isnot(None))
                .group_by(User.current_app_version)
                .all()
            )
            out = []
            for r in rels:
                d = self._serialize_release(r)
                d["download_count"] = int(dl_counts.get(r.id, 0))
                d["active_users_on_version"] = int(ver_users.get(r.version, 0))
                out.append(d)
            return web.json_response({"ok": True, "releases": out})

    async def _handle_release_upload(self, request: web.Request, actor_id: str, actor_email: str, is_ci: bool = False) -> web.Response:
        reader = await request.multipart()
        fields: Dict[str, str] = {}
        saved_file_meta: Optional[Tuple[str, str, int, str]] = None

        while True:
            part = await reader.next()
            if part is None:
                break
            if part.filename:
                ver_tmp = fields.get("version") or "staging"
                saved_file_meta = await self.storage.save_stream(ver_tmp, part.filename, part)
            else:
                fields[part.name or ""] = (await part.text()).strip()

        version = fields.get("version", "").strip()
        if not version or not re.match(r"^\d+\.\d+\.\d+", version):
            return _json_error("Phiên bản phải đúng chuẩn SemVer (VD: 1.0.0 hoặc 15.2.0).")
        if not saved_file_meta:
            return _json_error("Vui lòng đính kèm tệp bộ cài (.zip / .exe / .msi).")

        fname, storage_key, fsize, sha256_hex = saved_file_meta
        ci_status = fields.get("ci_status", "PASSED" if is_ci else "MANUAL").upper()
        if is_ci and ci_status != "PASSED":
            return _json_error("Không chấp nhận phát hành bản build khi kiểm thử tự động (CI) thất bại.", 400, "CI_TESTS_FAILED")

        build_number = fields.get("build_number") or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d.%H%M")
        channel = fields.get("channel", "STABLE").upper()
        is_mandatory = fields.get("is_mandatory", "false").lower() in ("1", "true", "yes")
        file_type = fields.get("file_type", "PORTABLE_ZIP").upper()
        is_signed = fields.get("is_signed", "false").lower() in ("1", "true", "yes")
        sig_info = fields.get("signature_info") or ("Đã ký số Authenticode" if is_signed else "Chưa cấu hình chứng thư ký số")

        with self.SessionLocal() as db:
            prod = db.query(SoftwareProduct).filter_by(slug="qs-bridge-road-automation").first()
            if db.query(SoftwareRelease).filter_by(product_id=prod.id, version=version).first():
                return _json_error(f"Phiên bản {version} đã tồn tại. Vui lòng tăng số phiên bản.", 409, "VERSION_EXISTS")

            # By default CI uploads land in TESTING (requiring Admin Publish confirmation!)
            init_status = "TESTING" if is_ci else fields.get("status", "DRAFT").upper()
            if init_status not in ("DRAFT", "TESTING"):
                init_status = "DRAFT"

            rel = SoftwareRelease(
                product_id=prod.id,
                version=version,
                build_number=build_number,
                channel=channel,
                status=init_status,
                is_latest=False,
                is_mandatory=is_mandatory,
                min_supported_version=fields.get("min_supported_version") or None,
                os_support=fields.get("os_support") or "Windows 10 / 11 (64-bit)",
                system_requirements=fields.get("system_requirements") or "Windows 10/11 64-bit, RAM >= 8GB, Ổ cứng trống >= 2GB",
                ci_status=ci_status,
                test_summary=fields.get("test_summary") or "",
                created_by=actor_id,
            )
            db.add(rel)
            db.flush()

            db.add(ReleaseFile(
                release_id=rel.id,
                filename=fname,
                storage_key=storage_key,
                file_size_bytes=fsize,
                sha256_hex=sha256_hex,
                signature_info=sig_info,
                is_signed=is_signed,
                file_type=file_type,
            ))
            db.add(ReleaseNote(
                release_id=rel.id,
                new_features=fields.get("new_features") or "",
                improvements=fields.get("improvements") or "",
                bug_fixes=fields.get("bug_fixes") or "",
                known_issues=fields.get("known_issues") or "",
                upgrade_requirements=fields.get("upgrade_requirements") or "Tự động bảo toàn dữ liệu dự án cục bộ khi nâng cấp.",
            ))
            write_audit_log(
                db, "RELEASE_UPLOADED", actor_id, actor_email, "release", version, "SUCCESS", _client_ip(request),
                {"filename": fname, "sha256": sha256_hex, "size": fsize, "ci": is_ci},
            )
            db.commit()
            rel_full = (
                db.query(SoftwareRelease)
                .options(joinedload(SoftwareRelease.files), joinedload(SoftwareRelease.notes))
                .filter_by(id=rel.id)
                .first()
            )
            data_out = self._serialize_release(rel_full)

        return web.json_response({"ok": True, "release": data_out}, status=201)

    async def api_admin_release_upload(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "releases.upload")
            if err:
                return err
            aid, aemail = actor.id, actor.email
        return await self._handle_release_upload(request, aid, aemail, is_ci=False)

    async def api_ci_release_upload(self, request: web.Request) -> web.Response:
        tok = request.headers.get("X-CI-Token", "").strip()
        if not self.settings.ci_api_token or not tok or tok != self.settings.ci_api_token:
            return _json_error("CI API Token không hợp lệ hoặc chưa cấu hình.", 401, "INVALID_CI_TOKEN")
        return await self._handle_release_upload(request, "CI_PIPELINE", "ci-pipeline@system", is_ci=True)

    async def api_admin_release_update_notes(self, request: web.Request) -> web.Response:
        rid = request.match_info["id"]
        body = await request.json()
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "releases.upload")
            if err:
                return err
            rel = db.query(SoftwareRelease).options(joinedload(SoftwareRelease.notes)).filter_by(id=rid).first()
            if not rel:
                return _json_error("Không tìm thấy phiên bản.", 404)
            if "is_mandatory" in body:
                rel.is_mandatory = bool(body["is_mandatory"])
            if "min_supported_version" in body:
                rel.min_supported_version = str(body["min_supported_version"] or "").strip() or None
            if not rel.notes:
                rel.notes = ReleaseNote(release_id=rel.id)
                db.add(rel.notes)
            for fld in ("new_features", "improvements", "bug_fixes", "known_issues", "upgrade_requirements"):
                if fld in body:
                    setattr(rel.notes, fld, str(body[fld] or ""))
            write_audit_log(db, "RELEASE_NOTES_UPDATED", actor.id, actor.email, "release", rel.version, "SUCCESS", _client_ip(request))
            db.commit()
        return web.json_response({"ok": True, "message": "Đã lưu Release Notes."})

    async def api_admin_release_publish(self, request: web.Request) -> web.Response:
        rid = request.match_info["id"]
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "releases.publish", super_admin_only=True)
            if err:
                return err
            rel = db.query(SoftwareRelease).options(joinedload(SoftwareRelease.files)).filter_by(id=rid).first()
            if not rel:
                return _json_error("Không tìm thấy phiên bản.", 404)
            if not rel.files:
                return _json_error("Phiên bản chưa có file bộ cài, không thể phát hành.", 400)
            if rel.ci_status == "FAILED":
                return _json_error("Bản build có kết quả kiểm thử thất bại, không thể phát hành lên kênh Stable.", 400)

            db.query(SoftwareRelease).filter(SoftwareRelease.product_id == rel.product_id, SoftwareRelease.is_latest == True).update({"is_latest": False})
            rel.status = "PUBLISHED"
            rel.is_latest = True
            rel.published_at = utcnow()
            write_audit_log(db, "RELEASE_PUBLISHED", actor.id, actor.email, "release", rel.version, "SUCCESS", _client_ip(request))
            ver = rel.version
            db.commit()
        return web.json_response({"ok": True, "message": f"Đã phát hành chính thức phiên bản {ver}."})

    async def api_admin_release_rollback(self, request: web.Request) -> web.Response:
        rid = request.match_info["id"]
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "releases.rollback", super_admin_only=True)
            if err:
                return err
            rel = db.query(SoftwareRelease).filter_by(id=rid).first()
            if not rel:
                return _json_error("Không tìm thấy phiên bản.", 404)
            rel.status = "ROLLED_BACK"
            rel.is_latest = False

            # Restore most recent previous PUBLISHED release as latest
            prev = (
                db.query(SoftwareRelease)
                .filter(SoftwareRelease.product_id == rel.product_id, SoftwareRelease.status == "PUBLISHED", SoftwareRelease.id != rel.id)
                .order_by(desc(SoftwareRelease.published_at))
                .first()
            )
            restored_ver = None
            if prev:
                prev.is_latest = True
                restored_ver = prev.version
            write_audit_log(
                db, "RELEASE_ROLLED_BACK", actor.id, actor.email, "release", rel.version, "SUCCESS", _client_ip(request),
                {"restored_latest": restored_ver},
            )
            db.commit()
        return web.json_response({
            "ok": True,
            "rolled_back": rel.version,
            "restored_latest": restored_ver,
            "message": f"Đã thu hồi bản {rel.version}" + (f" và khôi phục bản ổn định {restored_ver}." if restored_ver else "."),
        })

    # =========================================================================
    # CENTRALIZED NOTIFICATION CENTER, AUDIT LOGS, TICKETS & SETTINGS
    # =========================================================================
    async def api_admin_notifications_list(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "notifications.send")
            if err:
                return err
            rows = db.query(Notification).order_by(desc(Notification.created_at)).limit(60).all()
            return web.json_response({
                "ok": True,
                "notifications": [
                    {
                        "id": n.id,
                        "title": n.title,
                        "body": n.body,
                        "notif_type": n.notif_type,
                        "priority": n.priority,
                        "target_scope": n.target_scope,
                        "target_filter": n.target_filter,
                        "channels": n.channels,
                        "sent_count": n.sent_count,
                        "created_at": fmt_dt(n.created_at),
                    }
                    for n in rows
                ],
            })

    async def api_admin_notifications_send(self, request: web.Request) -> web.Response:
        body = await request.json()
        title = str(body.get("title") or "").strip()
        msg_body = str(body.get("body") or "").strip()
        notif_type = str(body.get("notif_type") or "IMPORTANT").upper()
        priority = str(body.get("priority") or "NORMAL").upper()
        target_scope = str(body.get("target_scope") or "APPROVED").upper()
        target_filter = str(body.get("target_filter") or "").strip()
        channels = str(body.get("channels") or "WEB,DESKTOP,EMAIL").upper()

        if len(title) < 3 or len(msg_body) < 3:
            return _json_error("Vui lòng nhập Tiêu đề và Nội dung thông báo.")

        email_targets: List[Tuple[str, str, int]] = []
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "notifications.send")
            if err:
                return err

            uq = db.query(User)
            if target_scope == "APPROVED":
                uq = uq.filter(User.status.in_(ACTIVE_USER_STATUSES))
            elif target_scope == "BY_STATUS" and target_filter:
                uq = uq.filter(User.status == target_filter.upper())
            elif target_scope == "BY_VERSION" and target_filter:
                uq = uq.filter(User.current_app_version == target_filter)
            recipients = uq.all()

            notif = Notification(
                title=title,
                body=msg_body,
                notif_type=notif_type,
                priority=priority,
                target_scope=target_scope,
                target_filter=target_filter,
                channels=channels,
                sent_count=len(recipients),
                created_by=actor.id,
            )
            db.add(notif)
            db.flush()

            send_mail = "EMAIL" in channels
            for u in recipients:
                rec = NotificationReceipt(
                    notification_id=notif.id,
                    user_id=u.id,
                    email_status="PENDING" if send_mail else "SKIPPED",
                )
                db.add(rec)
                db.flush()
                if send_mail:
                    email_targets.append((u.email, u.full_name, rec.id))

            write_audit_log(
                db, "NOTIFICATION_SENT", actor.id, actor.email, "notification", notif.id, "SUCCESS", _client_ip(request),
                {"scope": target_scope, "count": len(recipients), "channels": channels},
            )
            nid = notif.id
            db.commit()

        # Deliver emails cleanly with retry & status recording
        if email_targets:
            sent_ids = []
            failed_ids = []
            for to_email, to_name, rec_id in email_targets:
                res = await self.email.send_broadcast_notification(to_email, to_name, title, msg_body, notif_type)
                if res.get("status") in ("SENT", "OUTBOX_SAVED"):
                    sent_ids.append(rec_id)
                else:
                    failed_ids.append(rec_id)
            with self.SessionLocal() as db:
                if sent_ids:
                    db.query(NotificationReceipt).filter(NotificationReceipt.id.in_(sent_ids)).update(
                        {"email_status": "SENT", "email_sent_at": utcnow()}, synchronize_session=False
                    )
                if failed_ids:
                    db.query(NotificationReceipt).filter(NotificationReceipt.id.in_(failed_ids)).update(
                        {"email_status": "FAILED"}, synchronize_session=False
                    )
                db.commit()

        return web.json_response({"ok": True, "notification_id": nid, "sent_count": len(email_targets) or len(recipients)}, status=201)

    async def api_admin_audit_logs(self, request: web.Request) -> web.Response:
        action_f = request.query.get("action", "").strip().upper()
        limit = min(200, max(10, int(request.query.get("limit", "100") or 100)))
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "audit.view")
            if err:
                return err
            qry = db.query(AuditLog)
            if action_f:
                qry = qry.filter(AuditLog.action.like(f"%{action_f}%"))
            rows = qry.order_by(desc(AuditLog.created_at)).limit(limit).all()
            return web.json_response({
                "ok": True,
                "logs": [
                    {
                        "id": a.id,
                        "actor_email": a.actor_email or "system",
                        "action": a.action,
                        "target_type": a.target_type or "",
                        "target_id": a.target_id or "",
                        "result": a.result,
                        "ip_address": a.ip_address or "",
                        "details": a.details_json or "{}",
                        "created_at": fmt_dt(a.created_at),
                    }
                    for a in rows
                ],
            })

    async def api_admin_tickets_list(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "tickets.manage")
            if err:
                return err
            rows = db.query(SupportTicket).order_by(desc(SupportTicket.created_at)).limit(100).all()
            return web.json_response({
                "ok": True,
                "tickets": [
                    {
                        "id": t.id,
                        "requester_name": t.requester_name,
                        "requester_email": t.requester_email,
                        "category": t.category,
                        "subject": t.subject,
                        "message": t.message,
                        "status": t.status,
                        "admin_reply": t.admin_reply or "",
                        "created_at": fmt_dt(t.created_at),
                    }
                    for t in rows
                ],
            })

    async def api_admin_ticket_reply(self, request: web.Request) -> web.Response:
        tid = request.match_info["id"]
        body = await request.json()
        reply_txt = str(body.get("admin_reply") or "").strip()
        new_status = str(body.get("status") or "RESOLVED").upper()
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "tickets.manage")
            if err:
                return err
            t = db.query(SupportTicket).filter_by(id=tid).first()
            if not t:
                return _json_error("Không tìm thấy yêu cầu hỗ trợ.", 404)
            t.admin_reply = reply_txt
            t.status = new_status
            t.replied_by = actor.id
            write_audit_log(db, "TICKET_REPLIED", actor.id, actor.email, "ticket", t.id, "SUCCESS", _client_ip(request), {"status": new_status})
            req_email, req_name, subj = t.requester_email, t.requester_name, t.subject
            db.commit()
        if reply_txt:
            await self.email.send_broadcast_notification(req_email, req_name, f"Phản hồi hỗ trợ: {subj}", reply_txt, "SUPPORT_REPLY")
        return web.json_response({"ok": True})

    async def api_admin_settings_get(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "settings.manage", super_admin_only=True)
            if err:
                return err
            rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
            return web.json_response({
                "ok": True,
                "settings": [
                    {"key": r.key, "value": json.loads(r.value_json), "description": r.description or "", "updated_at": fmt_dt(r.updated_at)}
                    for r in rows
                ],
            })

    async def api_admin_settings_update(self, request: web.Request) -> web.Response:
        body = await request.json()
        updates = body.get("settings") or {}
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "settings.manage", super_admin_only=True)
            if err:
                return err
            for k, v in updates.items():
                row = db.query(SystemSetting).filter_by(key=str(k)).first()
                if row:
                    row.value_json = json.dumps(v)
                    row.updated_by = actor.id
                else:
                    db.add(SystemSetting(key=str(k), value_json=json.dumps(v), updated_by=actor.id))
            write_audit_log(db, "SETTINGS_UPDATED", actor.id, actor.email, "system_settings", "bulk", "SUCCESS", _client_ip(request), {"keys": list(updates.keys())})
            db.commit()
        return web.json_response({"ok": True})

    async def api_admin_email_status(self, request: web.Request) -> web.Response:
        with self.SessionLocal() as db:
            _a, _s, _r, _p, err = self._require_perm(db, request, "email.manage", super_admin_only=True)
            if err:
                return err
        outbox_files = sorted(self.settings.email_outbox_dir.glob("*.json"), reverse=True)[:20] if self.settings.email_outbox_dir.exists() else []
        recent_outbox = []
        for f in outbox_files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                recent_outbox.append({"timestamp": d.get("timestamp"), "to": d.get("to"), "subject": d.get("subject"), "template": d.get("template")})
            except Exception:
                pass
        return web.json_response({
            "ok": True,
            "smtp_configured": self.email.smtp_configured,
            "smtp_host": self.settings.smtp_host or "(Chưa cấu hình)",
            "smtp_port": self.settings.smtp_port,
            "smtp_from": f"{self.settings.smtp_from_name} <{self.settings.smtp_from_email}>",
            "recent_outbox": recent_outbox,
        })

    async def api_admin_email_test(self, request: web.Request) -> web.Response:
        body = await request.json()
        to_email = str(body.get("to_email") or "").strip()
        with self.SessionLocal() as db:
            actor, _s, _r, _p, err = self._require_perm(db, request, "email.manage", super_admin_only=True)
            if err:
                return err
            target_mail = to_email or actor.email
            write_audit_log(db, "EMAIL_SYSTEM_TEST", actor.id, actor.email, "email", target_mail, "SUCCESS", _client_ip(request))
            db.commit()
        res = await self.email.send_broadcast_notification(
            target_mail, "Super Admin", "Kiểm tra hệ thống Email", "Email kiểm tra kết nối từ QS BRIDGE & ROAD AUTOMATION.", "SYSTEM_TEST"
        )
        return web.json_response({"ok": True, "delivery": res})

    async def api_health(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "service": "qs-bridge-road-platform", "env": self.settings.env})

    def create_web_app(self) -> web.Application:
        app = web.Application(
            client_max_size=self.settings.max_upload_bytes,
            middlewares=[_security_headers_middleware()],
        )
        app["platform"] = self

        # Public Static Assets ONLY (private_storage is NEVER mounted here!)
        static_dir = BASE_DIR / "static"
        static_dir.mkdir(parents=True, exist_ok=True)
        app.router.add_static("/static", static_dir, show_index=False)

        # Public Website Pages
        app.router.add_get("/", self.page_home)
        app.router.add_get("/features", self.page_features)
        app.router.add_get("/du-toan", self.page_du_toan)
        app.router.add_get("/du-toan/nhom/{slug}", self.page_du_toan_category)
        app.router.add_get("/du-toan/tim-kiem", self.page_du_toan_search)
        app.router.add_get("/du-toan/bai-viet/{slug}", self.page_du_toan_article)
        app.router.add_get("/tra-dinh-muc", self.page_tra_dinh_muc)
        app.router.add_get("/api/du-toan/dataset", self.api_du_toan_dataset)
        app.router.add_get("/releases", self.page_releases)
        app.router.add_get("/download", self.page_download)
        app.router.add_get("/support", self.page_support)
        app.router.add_get("/lien-he", self.page_contact)
        app.router.add_get("/login", self.page_login)
        app.router.add_get("/register", self.page_register)
        app.router.add_get("/verify-email", self.page_verify_email)
        app.router.add_get("/account", self.page_account)
        app.router.add_get("/admin", self.page_admin)
        app.router.add_get("/robots.txt", self.page_robots_txt)
        app.router.add_get("/sitemap.xml", self.page_sitemap_xml)
        app.router.add_get("/favicon.ico", self.page_favicon_ico)
        app.router.add_get("/apple-touch-icon.png", self.page_apple_touch_icon)
        app.router.add_get("/site.webmanifest", self.page_site_webmanifest)
        app.router.add_get("/admin-setup", self.page_admin_setup)
        app.router.add_get("/admin/email-action", self.page_admin_email_action)

        # Health & Auth APIs
        app.router.add_get("/api/health", self.api_health)
        app.router.add_post("/api/auth/admin-setup", self.api_admin_initial_setup)
        app.router.add_post("/api/auth/send-register-otp", self.api_send_register_otp)
        app.router.add_post("/api/auth/register", self.api_register)
        app.router.add_post("/api/auth/verify-email", self.api_verify_email)
        app.router.add_post("/api/auth/resend-verification", self.api_resend_verification)
        app.router.add_post("/api/auth/login", self.api_login)
        app.router.add_post("/api/auth/refresh", self.api_refresh)
        app.router.add_post("/api/auth/logout", self.api_logout)
        app.router.add_post("/api/auth/password-reset/request", self.api_password_reset_request)
        app.router.add_post("/api/auth/password-reset/confirm", self.api_password_reset_confirm)

        # User Self-Service APIs
        app.router.add_get("/api/me", self.api_me)
        app.router.add_post("/api/me/change-password", self.api_me_change_password)
        app.router.add_get("/api/me/notifications", self.api_me_notifications)
        app.router.add_post("/api/me/notifications/{id}/read", self.api_mark_notification_read)

        # Releases, Signed Downloads & Desktop Auto-Update APIs
        app.router.add_get("/api/releases/public", self.api_public_releases)
        app.router.add_post("/api/downloads/request/{release_id}", self.api_request_download)
        app.router.add_get("/api/downloads/file/{token}", self.api_download_file)
        app.router.add_get("/api/desktop/check-update", self.api_desktop_check_update)
        app.router.add_post("/api/desktop/request-update", self.api_desktop_request_update)
        app.router.add_post("/api/desktop/update-completed", self.api_desktop_update_completed)
        app.router.add_post("/api/support/tickets", self.api_create_ticket)

        # CI/CD Automated Release Upload API
        app.router.add_post("/api/ci/releases", self.api_ci_release_upload)

        # Admin Management Portal APIs
        app.router.add_get("/api/admin/dashboard", self.api_admin_dashboard)
        app.router.add_get("/api/admin/users", self.api_admin_users_list)
        app.router.add_get("/api/admin/users/export.csv", self.api_admin_users_export_csv)
        app.router.add_post("/api/admin/users/{id}/approve", self.api_admin_approve_user)
        app.router.add_post("/api/admin/users/{id}/reject", self.api_admin_reject_user)
        app.router.add_post("/api/admin/users/{id}/status", self.api_admin_change_user_status)
        app.router.add_post("/api/admin/users/{id}/role", self.api_admin_set_user_role)
        app.router.add_post("/api/admin/users/{id}/reset-devices", self.api_admin_reset_user_devices)
        app.router.add_get("/api/admin/devices", self.api_admin_devices_list)
        app.router.add_post("/api/admin/devices/{id}/status", self.api_admin_device_status)
        app.router.add_get("/api/admin/releases", self.api_admin_releases_list)
        app.router.add_post("/api/admin/releases/upload", self.api_admin_release_upload)
        app.router.add_post("/api/admin/releases/{id}/notes", self.api_admin_release_update_notes)
        app.router.add_post("/api/admin/releases/{id}/publish", self.api_admin_release_publish)
        app.router.add_post("/api/admin/releases/{id}/rollback", self.api_admin_release_rollback)
        app.router.add_get("/api/admin/notifications", self.api_admin_notifications_list)
        app.router.add_post("/api/admin/notifications", self.api_admin_notifications_send)
        app.router.add_get("/api/admin/audit-logs", self.api_admin_audit_logs)
        app.router.add_get("/api/admin/tickets", self.api_admin_tickets_list)
        app.router.add_post("/api/admin/tickets/{id}/reply", self.api_admin_ticket_reply)
        app.router.add_get("/api/admin/settings", self.api_admin_settings_get)
        app.router.add_post("/api/admin/settings", self.api_admin_settings_update)
        app.router.add_get("/api/admin/email-status", self.api_admin_email_status)
        app.router.add_post("/api/admin/email-test", self.api_admin_email_test)
        app.router.add_get("/api/admin/update-requests", self.api_admin_list_update_requests)
        app.router.add_post("/api/admin/update-requests/{id}/{decision}", self.api_admin_decide_update_request)

        return app


def run_server():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    platform = PlatformApp()
    app = platform.create_web_app()
    logger.info("Starting QS BRIDGE & ROAD Platform on http://%s:%d", platform.settings.host, platform.settings.port)
    web.run_app(app, host=platform.settings.host, port=platform.settings.port)


if __name__ == "__main__":
    run_server()
