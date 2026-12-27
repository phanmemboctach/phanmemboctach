# HƯỚNG DẪN TRIỂN KHAI & VẬN HÀNH HỆ SINH THÁI QS BRIDGE & ROAD AUTOMATION

## 1. Chạy thử nghiệm ngay trên máy tính (Development / Staging)
```powershell
python -m web_platform.bootstrap_admin --email <email-chinh-cua-ban@gmail.com>
python -m web_platform.server
```
- Website chính thức: `http://127.0.0.1:8080`
- Admin Portal & Software Release Center: `http://127.0.0.1:8080/admin`
- Đăng nhập bằng Email Super Admin + Mật khẩu + Mã 6 số từ Google Authenticator (TOTP).

## 2. Triển khai chính thức lên Internet (Production VPS + HTTPS)
1. Thuê VPS Linux (Ubuntu 22.04/24.04, >= 2 vCPU, 4GB RAM) và trỏ bản ghi DNS `A` của tên miền (VD: `qs.tenmiencuaban.vn`) về IP của VPS.
2. Cài Docker & Docker Compose trên VPS, sao chép thư mục `web_platform/` lên server.
3. Tạo file `web_platform/.env` từ `web_platform/.env.example`, điền:
   - `PUBLIC_BASE_URL=https://qs.tenmiencuaban.vn`
   - `QS_DOMAIN=qs.tenmiencuaban.vn`
   - `SECRET_KEY`, `CI_API_TOKEN`, `POSTGRES_PASSWORD` (chuỗi ngẫu nhiên mạnh)
   - `ADMIN_EMAIL=<email-gmail-chinh-cua-ban>`
   - Thông số SMTP thật (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` từ Resend / SendGrid / Gmail App Password).
4. Khởi chạy stack (PostgreSQL + Backend + Caddy Auto-SSL Let's Encrypt):
   ```bash
   cd web_platform
   docker compose up -d --build
   docker compose exec app python -m web_platform.bootstrap_admin
   ```
5. Cấu hình GitHub Actions Secrets (`QS_PLATFORM_URL`, `QS_CI_API_TOKEN`, và tùy chọn `WINDOWS_CERT_PFX_B64` / `WINDOWS_CERT_PASSWORD` nếu có chứng thư ký số Authenticode). Mỗi khi gắn tag `v15.1.0` và push, CI sẽ tự build, chạy test, đóng gói, tính SHA-256 và tải lên Software Release Center ở trạng thái `TESTING` chờ Super Admin bấm **Publish**.

## 3. Sao lưu & Khôi phục CSDL (Backup & Disaster Recovery)
```bash
# Tạo bản sao lưu định kỳ (nên đặt cron chạy mỗi ngày lúc 02:00)
python -m web_platform.scripts.backup_and_restore backup

# Khôi phục từ bản sao lưu khi có sự cố
python -m web_platform.scripts.backup_and_restore restore <duong-dan-file-backup>
```
