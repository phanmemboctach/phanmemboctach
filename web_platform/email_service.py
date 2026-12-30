"""
Branded Email Delivery Service with Queue, Retry & Dev Outbox Fallback.
Supports all 10 required automated email notifications for QS BRIDGE & ROAD AUTOMATION.
Never hardcodes Gmail/SMTP passwords in source code — reads exclusively from Settings/env.
"""
from __future__ import annotations

import asyncio
import datetime
import json
import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, Optional

import requests

from .config import Settings

logger = logging.getLogger("qs_platform.email")


def _wrap_brand_html(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:18px;background:#FFFFFF;font-family:'Segoe UI',Arial,sans-serif;color:#1F2937;">
  <div style="max-width:580px;margin:0 auto;border:1px solid #E5E7EB;border-radius:8px;padding:22px 24px;">
    <div style="font-size:15px;font-weight:700;color:#1D4ED8;margin-bottom:12px;border-bottom:1px solid #E5E7EB;padding-bottom:10px;">
      QS Bridge &amp; Road Automation
    </div>
    <h3 style="margin:0 0 12px 0;font-size:17px;color:#0F172A;">{title}</h3>
    <div style="font-size:14px;line-height:1.6;color:#334155;">{body_html}</div>
    <div style="margin-top:20px;padding-top:12px;border-top:1px solid #F1F5F9;font-size:12px;color:#64748B;">
      Trân trọng,<br>Đội ngũ hỗ trợ kỹ thuật QS Bridge &amp; Road Automation
    </div>
  </div>
</body>
</html>"""


class EmailService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.email_outbox_dir.mkdir(parents=True, exist_ok=True)
        self.last_outbox_records: list[Dict[str, str]] = []

    @property
    def smtp_configured(self) -> bool:
        return bool(
            self.settings.brevo_api_key
            or self.settings.email_webhook_url
            or (self.settings.smtp_host and self.settings.smtp_user and self.settings.smtp_password)
        )

    def _send_brevo_sync(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        r = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": self.settings.brevo_api_key, "Content-Type": "application/json"},
            json={
                "sender": {"name": self.settings.smtp_from_name, "email": self.settings.smtp_from_email},
                "to": [{"email": to_email}],
                "subject": f"[QS BRIDGE & ROAD] {subject}",
                "htmlContent": html_body,
                "textContent": text_body,
            },
            timeout=12,
        )
        if not r.ok:
            raise RuntimeError(f"Brevo API HTTP {r.status_code}: {r.text[:200]}")

    def _send_webhook_sync(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        r = requests.post(
            self.settings.email_webhook_url,
            json={
                "secret": self.settings.email_webhook_secret,
                "to": to_email,
                "subject": subject,
                "html": html_body,
                "text": text_body,
                "from_name": "QS Bridge & Road",
            },
            timeout=15,
            allow_redirects=True,
        )
        body = (r.text or "").strip()
        if not r.ok or body != "OK":
            raise RuntimeError(f"Email Webhook HTTP {r.status_code}: {body[:200]}")

    def _send_smtp_sync(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"[QS BRIDGE & ROAD] {subject}"
        msg["From"] = f"{self.settings.smtp_from_name} <{self.settings.smtp_from_email}>"
        msg["To"] = to_email
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=8) as server:
            if self.settings.smtp_use_tls:
                server.starttls()
            server.login(self.settings.smtp_user, self.settings.smtp_password)
            server.send_message(msg)

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        template_key: str = "GENERIC",
        max_retries: int = 2,
    ) -> Dict[str, str]:
        full_html = _wrap_brand_html(subject, html_body)
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

        if self.settings.email_webhook_url:
            try:
                await asyncio.to_thread(self._send_webhook_sync, to_email, subject, full_html, text_body)
                return {"status": "SENT", "mode": "HTTPS_WEBHOOK", "to": to_email, "template": template_key}
            except Exception as exc:
                logger.warning("HTTPS Email Webhook failed for %s: %s", to_email, exc)
                return {"status": "FAILED", "mode": "HTTPS_WEBHOOK", "to": to_email, "error": str(exc)}

        if self.settings.brevo_api_key:
            try:
                await asyncio.to_thread(self._send_brevo_sync, to_email, subject, full_html, text_body)
                return {"status": "SENT", "mode": "BREVO_HTTPS", "to": to_email, "template": template_key}
            except Exception as exc:
                logger.warning("Brevo HTTPS API failed for %s: %s", to_email, exc)
                return {"status": "FAILED", "mode": "BREVO_HTTPS", "to": to_email, "error": str(exc)}

        if self.settings.smtp_host and self.settings.smtp_user and self.settings.smtp_password:
            last_err = ""
            for attempt in range(1, max_retries + 1):
                try:
                    await asyncio.to_thread(self._send_smtp_sync, to_email, subject, full_html, text_body)
                    return {"status": "SENT", "mode": "SMTP", "to": to_email, "template": template_key}
                except Exception as exc:
                    last_err = str(exc)
                    logger.warning("SMTP attempt %d/%d failed for %s: %s", attempt, max_retries, to_email, exc)
                    if attempt < max_retries:
                        await asyncio.sleep(0.5 * attempt)
            return {"status": "FAILED", "mode": "SMTP", "to": to_email, "error": last_err}

        # Dev/Test local outbox (no fake claim of external SMTP delivery; saved clearly for inspection & tests)
        rec = {
            "timestamp": ts,
            "to": to_email,
            "subject": f"[QS BRIDGE & ROAD] {subject}",
            "template": template_key,
            "text": text_body,
            "html": full_html,
            "mode": "LOCAL_OUTBOX",
        }
        out_file = self.settings.email_outbox_dir / f"{ts}_{template_key}.json"
        out_file.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        self.last_outbox_records.append(rec)
        if len(self.last_outbox_records) > 100:
            self.last_outbox_records.pop(0)
        return {"status": "OUTBOX_SAVED", "mode": "LOCAL_OUTBOX", "to": to_email, "file": str(out_file)}

    async def send_verification_email(self, to_email: str, full_name: str, verify_url: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Cảm ơn bạn đã đăng ký tài khoản sử dụng phần mềm <b>QS BRIDGE &amp; ROAD AUTOMATION</b>.</p>"
            f"<p>Vui lòng nhấn vào đường dẫn dưới đây để xác thực địa chỉ email của bạn (hiệu lực 24 giờ, chỉ sử dụng một lần):</p>"
            f"<p style='margin:20px 0;'><a href='{verify_url}' style='background:#2868B2;color:#FFFFFF;padding:11px 22px;text-decoration:none;font-weight:600;display:inline-block;'>Xác thực Email ngay</a></p>"
            f"<p style='font-size:12px;color:#64748B;'>Nếu nút không hoạt động, sao chép đường dẫn: {verify_url}</p>"
        )
        text = f"Xin chào {full_name},\nXác thực email tại: {verify_url}"
        return await self.send_email(to_email, "Xác nhận đăng ký tài khoản", html, text, "VERIFY_EMAIL")

    async def send_email_verified_pending_approval(self, to_email: str, full_name: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Địa chỉ email của bạn đã được xác thực thành công.</p>"
            f"<p>Tài khoản hiện đang ở trạng thái <b>Chờ Admin phê duyệt (PENDING_APPROVAL)</b>. "
            f"Bạn sẽ nhận được email thông báo ngay khi Quản trị viên kích hoạt quyền tải và sử dụng phần mềm.</p>"
        )
        text = f"Xin chào {full_name},\nEmail đã xác thực thành công. Tài khoản đang chờ Admin phê duyệt."
        return await self.send_email(to_email, "Xác thực thành công — Đang chờ Admin phê duyệt", html, text, "PENDING_APPROVAL")

    async def send_account_approved(self, to_email: str, full_name: str, download_url: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Tài khoản của bạn đã được <b>Phê duyệt (APPROVED)</b>.</p>"
            f"<p>Bạn đã có thể tải bộ cài đặt chính thức và đăng nhập trực tiếp trên ứng dụng Windows QS BRIDGE &amp; ROAD AUTOMATION.</p>"
            f"<p style='margin:20px 0;'><a href='{download_url}' style='background:#2868B2;color:#FFFFFF;padding:11px 22px;text-decoration:none;font-weight:600;display:inline-block;'>Mở Cổng Tải Phần Mềm</a></p>"
        )
        text = f"Xin chào {full_name},\nTài khoản đã được phê duyệt. Tải phần mềm tại: {download_url}"
        return await self.send_email(to_email, "Tài khoản đã được phê duyệt", html, text, "APPROVED")

    async def send_account_rejected(self, to_email: str, full_name: str, reason: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Yêu cầu đăng ký tài khoản QS BRIDGE &amp; ROAD AUTOMATION của bạn chưa được phê duyệt.</p>"
            f"<p><b>Lý do:</b> {reason or 'Chưa đáp ứng điều kiện cấp quyền sử dụng.'}</p>"
        )
        text = f"Xin chào {full_name},\nTài khoản bị từ chối. Lý do: {reason}"
        return await self.send_email(to_email, "Thông báo kết quả xét duyệt tài khoản", html, text, "REJECTED")

    async def send_account_locked(self, to_email: str, full_name: str, status_label: str, reason: str = "") -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Tài khoản của bạn đã được chuyển sang trạng thái <b>{status_label}</b>.</p>"
            f"<p>{f'Lý do: {reason}' if reason else 'Vui lòng liên hệ Quản trị viên để được hỗ trợ.'}</p>"
        )
        text = f"Xin chào {full_name},\nTrạng thái tài khoản: {status_label}. {reason}"
        return await self.send_email(to_email, f"Thông báo thay đổi trạng thái tài khoản ({status_label})", html, text, "LOCKED")

    async def send_password_reset(self, to_email: str, full_name: str, reset_url: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản của bạn (hiệu lực 60 phút):</p>"
            f"<p style='margin:20px 0;'><a href='{reset_url}' style='background:#2868B2;color:#FFFFFF;padding:11px 22px;text-decoration:none;font-weight:600;display:inline-block;'>Đặt lại mật khẩu</a></p>"
        )
        text = f"Xin chào {full_name},\nĐặt lại mật khẩu tại: {reset_url}"
        return await self.send_email(to_email, "Khôi phục mật khẩu tài khoản", html, text, "RESET_PASSWORD")

    async def send_broadcast_notification(self, to_email: str, full_name: str, title: str, body: str, notif_type: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<div style='background:#F8FAFC;border-left:4px solid #2868B2;padding:12px 16px;margin:12px 0;white-space:pre-line;'>{body}</div>"
        )
        text = f"Xin chào {full_name},\n\n{title}\n\n{body}"
        return await self.send_email(to_email, title, html, text, notif_type)

    async def send_admin_initial_setup_email(
        self, to_email: str, full_name: str, setup_url: str, totp_secret: str
    ) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{full_name}</b>,</p>"
            f"<p>Tài khoản <b>Super Admin chủ sở hữu</b> của hệ sinh thái <b>QS BRIDGE &amp; ROAD AUTOMATION</b> đã được khởi tạo cho email <b>{to_email}</b>.</p>"
            f"<p>Vui lòng nhấn vào liên kết bảo mật dưới đây (hiệu lực 24 giờ, chỉ sử dụng một lần) để tự đặt mật khẩu mạnh và kích hoạt xác thực 2 bước (MFA):</p>"
            f"<p style='margin:20px 0;'><a href='{setup_url}' style='background:#2868B2;color:#FFFFFF;padding:11px 22px;text-decoration:none;font-weight:600;display:inline-block;'>Thiết lập Mật khẩu &amp; MFA Super Admin</a></p>"
            f"<p style='font-size:12px;color:#475569;'>Mã cấu hình Authenticator (TOTP Secret): <code>{totp_secret}</code></p>"
        )
        text = (
            f"Xin chào {full_name},\n"
            f"Thiết lập mật khẩu & MFA cho Super Admin ({to_email}) tại liên kết dùng một lần:\n{setup_url}\n"
            f"TOTP Secret: {totp_secret}"
        )
        return await self.send_email(to_email, "Thiết lập Mật khẩu & MFA Super Admin (Liên kết 1 lần)", html, text, "ADMIN_INITIAL_SETUP")

    async def send_admin_new_user_approval_email(
        self,
        admin_email: str,
        user_name: str,
        user_email: str,
        organization: str,
        phone: str,
        approve_url: str,
        reject_url: str,
        stage_label: str = "Đăng ký mới",
    ) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>Admin</b>,</p>"
            f"<p>Hệ thống vừa ghi nhận người dùng <b>{stage_label}</b> cần bạn xét duyệt:</p>"
            f"<table style='width:100%;border-collapse:collapse;font-size:13.5px;margin:12px 0;'>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;width:140px;'><b>Họ và tên</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{user_name}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Email</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{user_email}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Đơn vị</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{organization or '—'}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Điện thoại</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{phone or '—'}</td></tr>"
            f"</table>"
            f"<p>Bạn có thể <b>Chấp nhận</b> hoặc <b>Từ chối</b> trực tiếp ngay trong email này (liên kết bảo mật dùng một lần, hiệu lực 72 giờ):</p>"
            f"<p style='margin:18px 0;'>"
            f"<a href='{approve_url}' style='background:#1E7E4D;color:#FFFFFF;padding:11px 20px;text-decoration:none;font-weight:700;display:inline-block;margin-right:10px;'>✔ Chấp nhận (Phê duyệt ngay)</a>"
            f"<a href='{reject_url}' style='background:#C53030;color:#FFFFFF;padding:11px 20px;text-decoration:none;font-weight:700;display:inline-block;'>✖ Từ chối</a>"
            f"</p>"
        )
        text = (
            f"Người dùng {stage_label}: {user_name} ({user_email}) - Đơn vị: {organization or '—'}\n"
            f"Chấp nhận ngay: {approve_url}\n"
            f"Từ chối: {reject_url}"
        )
        return await self.send_email(admin_email, f"[Cần duyệt] Người dùng mới: {user_name} ({user_email})", html, text, "ADMIN_NEW_USER_APPROVAL")

    async def send_admin_desktop_login_alert(
        self,
        admin_email: str,
        user_name: str,
        user_email: str,
        device_name: str,
        os_info: str,
        app_version: str,
        ip_address: str,
    ) -> Dict[str, str]:
        now_s = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        html = (
            f"<p>Xin chào <b>Admin</b>,</p>"
            f"<p>Có người dùng vừa <b>đăng nhập vào phần mềm Desktop QS BRIDGE &amp; ROAD AUTOMATION</b>:</p>"
            f"<table style='width:100%;border-collapse:collapse;font-size:13.5px;margin:12px 0;'>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;width:150px;'><b>Người dùng</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{user_name} ({user_email})</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Thiết bị</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{device_name} — {os_info or 'Windows'}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Phiên bản</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{app_version or '—'}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Địa chỉ IP / Lúc</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{ip_address} · {now_s}</td></tr>"
            f"</table>"
            f"<p style='font-size:12.5px;color:#5A6778;'>Bạn có thể xem danh sách thiết bị hoặc thu hồi quyền bất cứ lúc nào tại Admin Portal.</p>"
        )
        text = f"Đăng nhập Desktop: {user_name} ({user_email}) trên {device_name} ({os_info}), v{app_version}, IP {ip_address}."
        return await self.send_email(admin_email, f"[Đăng nhập phần mềm] {user_name} ({user_email})", html, text, "ADMIN_DESKTOP_LOGIN_ALERT")

    async def send_admin_update_request_approval(
        self,
        admin_email: str,
        user_name: str,
        user_email: str,
        from_version: str,
        to_version: str,
        device_name: str,
        approve_url: str,
        reject_url: str,
    ) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>Admin</b>,</p>"
            f"<p>Người dùng vừa nhấn <b>Cập nhật phần mềm</b> ngay trong ứng dụng Desktop và đang chờ bạn phê duyệt:</p>"
            f"<table style='width:100%;border-collapse:collapse;font-size:13.5px;margin:12px 0;'>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;width:160px;'><b>Người dùng</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{user_name} ({user_email})</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Thiết bị</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'>{device_name}</td></tr>"
            f"<tr><td style='padding:6px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Nâng cấp phiên bản</b></td><td style='padding:6px 10px;border:1px solid #E2E8F0;'><b>v{from_version}</b> &rarr; <b style='color:#2868B2;'>v{to_version}</b></td></tr>"
            f"</table>"
            f"<p>Nhấn <b>Phê duyệt cập nhật ngay</b> để phần mềm trên máy người dùng tự động tải và cập nhật (không cần cài đặt lại):</p>"
            f"<p style='margin:18px 0;'>"
            f"<a href='{approve_url}' style='background:#1E7E4D;color:#FFFFFF;padding:11px 20px;text-decoration:none;font-weight:700;display:inline-block;margin-right:10px;'>✔ Phê duyệt cập nhật ngay</a>"
            f"<a href='{reject_url}' style='background:#C53030;color:#FFFFFF;padding:11px 20px;text-decoration:none;font-weight:700;display:inline-block;'>✖ Từ chối</a>"
            f"</p>"
        )
        text = (
            f"Yêu cầu cập nhật phần mềm: {user_name} ({user_email}) từ v{from_version} lên v{to_version} ({device_name}).\n"
            f"Phê duyệt ngay: {approve_url}\n"
            f"Từ chối: {reject_url}"
        )
        return await self.send_email(
            admin_email,
            f"[Duyệt cập nhật v{to_version}] {user_name} ({user_email})",
            html,
            text,
            "ADMIN_UPDATE_REQUEST_APPROVAL",
        )

    async def send_user_update_approved(self, user_email: str, user_name: str, to_version: str) -> Dict[str, str]:
        html = (
            f"<p>Xin chào <b>{user_name}</b>,</p>"
            f"<p>Yêu cầu nâng cấp phần mềm <b>QS BRIDGE &amp; ROAD AUTOMATION</b> lên phiên bản <b style='color:#2868B2;'>v{to_version}</b> của bạn đã được Quản trị viên <b>Phê duyệt</b>.</p>"
            f"<p>Phần mềm trên máy của bạn sẽ tự động tải gói cập nhật và nâng cấp trực tiếp mà không cần cài đặt lại (toàn bộ dữ liệu dự án cục bộ được bảo toàn 100%).</p>"
        )
        text = f"Xin chào {user_name},\nAdmin đã phê duyệt cập nhật lên phiên bản v{to_version}. Phần mềm sẽ tự động cập nhật."
        return await self.send_email(user_email, f"Đã phê duyệt cập nhật phiên bản v{to_version}", html, text, "UPDATE_APPROVED")

    async def send_register_otp_email(self, to_email: str, otp_code: str) -> Dict[str, str]:
        html = (
            f"<p>Chào bạn,</p>"
            f"<p>Mã xác nhận đăng ký tài khoản phần mềm <b>QS Bridge &amp; Road</b> cho địa chỉ <b>{to_email}</b> là:</p>"
            f"<div style='margin:16px 0;padding:14px 20px;background:#F8FAFC;border:1px solid #CBD5E1;border-radius:6px;text-align:center;'>"
            f"<span style='font-size:28px;font-weight:700;letter-spacing:6px;color:#0F172A;font-family:Consolas,monospace;'>{otp_code}</span>"
            f"</div>"
            f"<p>Mã có hiệu lực trong 10 phút. Nếu bạn không yêu cầu đăng ký, bạn chỉ cần bỏ qua thư này.</p>"
        )
        text = f"Chào bạn,\n\nMã xác nhận đăng ký tài khoản QS Bridge & Road của bạn là: {otp_code}\nMã có hiệu lực trong 10 phút."
        return await self.send_email(to_email, "Mã xác nhận đăng ký tài khoản QS Bridge & Road", html, text, "REGISTER_OTP")

    async def send_admin_support_ticket_alert(
        self,
        admin_email: str,
        ticket_id: str,
        requester_name: str,
        requester_email: str,
        category: str,
        subject: str,
        message: str,
        admin_portal_url: str,
    ) -> Dict[str, str]:
        import html as _html

        cat_map = {
            "INSTALL": "Cài đặt phần mềm",
            "ACCOUNT": "Tài khoản & Đăng nhập",
            "TECHNICAL": "Kỹ thuật & Sử dụng",
            "LICENSE": "Bản quyền & Gia hạn",
            "OTHER": "Khác",
        }
        cat_label = cat_map.get(category.upper(), category)
        e_name = _html.escape(requester_name)
        e_email = _html.escape(requester_email)
        e_cat = _html.escape(cat_label)
        e_subj = _html.escape(subject)
        e_msg = _html.escape(message).replace("\n", "<br>")

        html_body = (
            f"<p>Xin chào <b>Chủ sở hữu</b>,</p>"
            f"<p>Có một <b>yêu cầu hỗ trợ mới</b> vừa được người dùng gửi từ website <b>QS BRIDGE &amp; ROAD AUTOMATION</b>:</p>"
            f"<table style='width:100%;border-collapse:collapse;font-size:13.5px;margin:12px 0;'>"
            f"<tr><td style='padding:7px 10px;border:1px solid #E2E8F0;background:#F8FAFC;width:150px;'><b>Người gửi</b></td><td style='padding:7px 10px;border:1px solid #E2E8F0;'><b>{e_name}</b></td></tr>"
            f"<tr><td style='padding:7px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Email liên hệ</b></td><td style='padding:7px 10px;border:1px solid #E2E8F0;'><a href='mailto:{e_email}'>{e_email}</a></td></tr>"
            f"<tr><td style='padding:7px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Nhóm vấn đề</b></td><td style='padding:7px 10px;border:1px solid #E2E8F0;'>{e_cat}</td></tr>"
            f"<tr><td style='padding:7px 10px;border:1px solid #E2E8F0;background:#F8FAFC;'><b>Tiêu đề</b></td><td style='padding:7px 10px;border:1px solid #E2E8F0;'><b>{e_subj}</b></td></tr>"
            f"<tr><td style='padding:7px 10px;border:1px solid #E2E8F0;background:#F8FAFC;vertical-align:top;'><b>Nội dung</b></td><td style='padding:7px 10px;border:1px solid #E2E8F0;line-height:1.55;'>{e_msg}</td></tr>"
            f"</table>"
            f"<p style='margin:16px 0;'>"
            f"<a href='{admin_portal_url}' style='background:#1D4ED8;color:#FFFFFF;padding:10px 18px;text-decoration:none;font-weight:700;border-radius:6px;display:inline-block;margin-right:10px;'>Mở trang Quản trị để phản hồi</a>"
            f"<a href='mailto:{e_email}?subject=Re:%20{e_subj}' style='background:#0F766E;color:#FFFFFF;padding:10px 18px;text-decoration:none;font-weight:700;border-radius:6px;display:inline-block;'>Trả lời trực tiếp qua Gmail</a>"
            f"</p>"
            f"<p style='font-size:12px;color:#64748B;'>Mã yêu cầu: #{_html.escape(ticket_id[:8])}</p>"
        )
        text_body = (
            f"Yêu cầu hỗ trợ mới từ {requester_name} ({requester_email})\n"
            f"Nhóm vấn đề: {cat_label}\n"
            f"Tiêu đề: {subject}\n"
            f"Nội dung:\n{message}\n\n"
            f"Mở trang quản trị để phản hồi: {admin_portal_url}"
        )
        return await self.send_email(
            admin_email,
            f"[Hỗ trợ - {cat_label}] {subject} — {requester_name}",
            html_body,
            text_body,
            "ADMIN_SUPPORT_TICKET",
        )
