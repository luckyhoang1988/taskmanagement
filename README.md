# ITTMS — Hệ thống Quản lý Công việc đội IT

Hệ thống quản lý, giao việc và theo dõi tiến độ cho đội IT (Manager + Employee).
MVP xây bằng **Django thuần** (session auth + template server-rendered + Bootstrap 5).

## Công nghệ
- Django 6.0 (tương thích Python 3.14; production có thể dùng 5.2 LTS)
- SQLite (dev) / PostgreSQL (production) — chuyển qua biến môi trường
- Bootstrap 5 + Bootstrap Icons (CDN), theme tím `#7B68EE`
- Email: console backend (dev) / SMTP (production)

## Cài đặt & chạy (dev)

```powershell
# 1. Tạo & kích hoạt virtualenv
python -m venv venv
venv\Scripts\activate

# 2. Cài dependencies
pip install -r requirements.txt

# 3. Tạo file .env (copy từ mẫu)
copy .env.example .env

# 4. Khởi tạo CSDL
python manage.py migrate

# 5. (Tùy chọn) Tạo dữ liệu demo
python manage.py seed_demo
#   -> manager / demo12345 (Quản lý), admin / demo12345 (superuser), nv1..nv5 / demo12345

# 6. Tạo tài khoản quản trị (nếu không dùng seed)
python manage.py createsuperuser

# 7. Chạy server
python manage.py runserver
```

Mở http://127.0.0.1:8000 → đăng nhập.
Trang quản trị Django: http://127.0.0.1:8000/admin/

## Tài khoản demo
| Tài khoản | Mật khẩu | Vai trò |
|-----------|----------|---------|
| `manager` | `demo12345` | Quản lý (toàn quyền nghiệp vụ) |
| `admin` | `demo12345` | Superuser kỹ thuật (Django admin) |
| `nv1`..`nv5` | `demo12345` | Nhân viên |

## Vai trò & phân quyền
Hệ thống dùng **phân quyền chi tiết (per-permission)** trên nền Group + Permission gốc của Django.
5 quyền capability:

| Quyền | Cho phép |
|-------|----------|
| `accounts.manage_users` | Quản lý người dùng & phân quyền |
| `tasks.manage_tasks` | Tạo/sửa/xóa/import/bulk + xem toàn bộ công việc |
| `tasks.manage_team` | Xem trang Nhóm |
| `tasks.view_reports` | Xem & xuất báo cáo |
| `tasks.manage_projects` | Quản lý dự án |

- **Vai trò (`role`) là preset**: user `manager` tự thuộc nhóm "Quản lý" (có đủ 5 quyền); `employee` mặc định không có quyền capability nào (chỉ thao tác task được giao cho mình, vi phạm → 403).
- **Cấp quyền lẻ**: tại trang **Quản lý người dùng** (`/accounts/users/`, cần quyền `accounts.manage_users`) có thể tích chọn từng quyền cho một nhân viên mà không cần biến họ thành Quản lý — ví dụ chỉ cho xem báo cáo.
- **Trang quản trị người dùng** (UI tiếng Việt): tạo / sửa / xóa, đổi vai trò, đặt lại mật khẩu, khóa/mở tài khoản. Có ràng buộc an toàn: không tự khóa/tự gỡ quyền của chính mình, luôn còn ≥1 Quản lý đang hoạt động. **Tài khoản superuser được bảo vệ**: Manager thường không thấy superuser trong danh sách và không thể sửa/đặt lại mật khẩu/khóa/xóa nó (chỉ superuser mới thao tác được) — tránh leo thang đặc quyền. Danh sách **lọc** theo từ khóa / vai trò / trạng thái / phòng ban và **phân trang** 25 người/trang (giữ nguyên bộ lọc khi chuyển trang).
- **Tự đổi mật khẩu**: mọi user (gồm nhân viên) đổi mật khẩu của chính mình tại trang **Hồ sơ** (`/accounts/profile/`) — bắt nhập mật khẩu cũ, chạy validator của Django, giữ nguyên phiên đăng nhập sau khi đổi.
- **Django admin** (`/admin/`) chỉ dành cho superuser kỹ thuật (`admin`); Manager nghiệp vụ dùng trang quản trị tiếng Việt nói trên.
- **Giao 1 việc cho nhiều người**: trường `Task.assignees` là ManyToMany — chọn nhiều nhân viên khi tạo/sửa việc. Mọi người được giao đều nhận thông báo, thấy việc ở dashboard/Kanban/lịch của mình và cập nhật được trạng thái. Báo cáo năng suất tính việc cho **từng người**. Import CSV: cột `assigned_to` cho nhiều username ngăn cách `;` (vd `nv1;nv2`).
- **Thông báo**: tự tạo + gửi email khi giao việc / đổi trạng thái (signals). Badge số chưa đọc trên navbar **tự cập nhật 20s/lần** qua AJAX (`/tasks/notifications/count/`) — không cần reload trang.
- **Điều hướng rõ ràng**: tab đang chọn được tô sáng trên navbar (template tag `nav_active`); thanh breadcrumb tiếng Việt phía trên mỗi trang cho biết đang đứng ở đâu (vd *Tổng quan / Công việc / Chi tiết*).

### Tính năng Phase 2
- **Bình luận** trên task (Manager ↔ Employee) + thông báo & email cho bên còn lại.
- **Nhật ký hoạt động** (audit trail): tạo, đổi trạng thái, gán lại, bình luận.
- **Theo dõi giờ**: giờ ước tính (Manager nhập) vs giờ thực tế (Employee nhập).
- **Tìm kiếm & lọc nâng cao**: theo từ khóa, trạng thái, ưu tiên, người thực hiện, khoảng ngày hạn.
- **Thao tác hàng loạt** (Manager): chọn nhiều task → đổi trạng thái / gán lại / xóa.
- **Nhập CSV**: tạo task hàng loạt từ file (`/tasks/import/`).
- **Email HTML** (template trong `templates/emails/`) thay cho text thuần.
- **Tùy chọn thông báo** từng user (`/notifications/preferences/`).
- **Báo cáo & phân tích** (`/reports/`): tỉ lệ hoàn thành, đúng hạn, năng suất theo nhân viên, biểu đồ Chart.js; **export Excel & PDF**.

### Tính năng Phase 3
- **Multi-project**: gom task theo dự án (`/projects/`), lọc & dashboard theo dự án.
- **Kanban kéo-thả** (`/kanban/`): đổi trạng thái bằng cách kéo thẻ (AJAX), lọc theo dự án.
- **Lịch** (`/calendar/`): hiển thị task theo hạn chót bằng FullCalendar (JSON feed).
- **Công việc con (sub-task)**: thêm task con, theo dõi % hoàn thành của nhóm con.
- **Phụ thuộc (dependencies)**: task chỉ được đánh dấu hoàn thành khi các task phụ thuộc đã xong (chặn ở cả form & Kanban).
- **File đính kèm**: upload/xóa tệp trên task (lưu trong `media/`).
- **Task lặp lại (recurring)**: hằng ngày/tuần/tháng — tự sinh occurrence kế tiếp khi hoàn thành. Lặp "hàng tháng" rơi đúng ngày của tháng kế (kẹp về ngày cuối nếu tháng đó ít ngày hơn, vd 31/01 → 28/02).
- **Webhook ngoài** (tương thích Slack incoming webhook): POST JSON khi tạo task / đổi trạng thái. Cấu hình trong Django admin → *Webhook*.

> Tích hợp Slack/Google Calendar/GitHub OAuth đầy đủ cần credentials & cấu hình ngoài → để Phase sau. Hiện dùng **outgoing webhook** (dán URL Slack incoming webhook vào admin là chạy).

### Tính năng Phase 4 (tối ưu, cảm hứng Base Wework)
- **Checklist trong task**: thêm các mục việc nhỏ tick hoàn thành ngay trong trang chi tiết, có thanh tiến độ X/Y; tick qua AJAX. Manager hoặc người được giao đều chỉnh được.
- **Người theo dõi (followers)**: bấm *Theo dõi* trên task để nhận thông báo dù không phải người giao/được giao.
- **Thông báo đổi trạng thái cho mọi bên**: khi đổi trạng thái, hệ thống báo cho **người giao + mọi người thực hiện + người theo dõi** (trừ chính người thao tác) — không chỉ riêng người giao như trước.
- **Nhân bản task**: từ menu trên task → *Nhân bản* tạo bản sao (kèm người thực hiện + checklist, trạng thái về *Mới*) rồi mở trang sửa để dùng như mẫu.
- **Thông báo bất đồng bộ**: email & webhook gửi ngoài luồng request (thread daemon) để không làm chậm thao tác; tắt/bật bằng biến `ASYNC_NOTIFICATIONS` (mặc định bật; tự tắt khi chạy test).

## Đồng bộ Active Directory (AD/LDAP)
Tạo/cập nhật tài khoản nhân viên từ **group AD** và cho **đăng nhập bằng mật khẩu AD** (không cần quản lý mật khẩu riêng cho ~50 người).

Bật bằng cách điền các biến trong `.env` (xem `.env.example`):

| Biến | Ý nghĩa |
|------|---------|
| `AD_SERVER` | `ldap://dc.cty.local` (hoặc `ldaps://...:636`). Để trống = tắt AD. |
| `AD_DOMAIN` | vd `bestpacific.com` — ghép `mã_nv@domain` khi đăng nhập |
| `AD_BASE_DN` | vd `DC=bestpacific,DC=com` |
| `AD_BIND_DN` / `AD_BIND_PASSWORD` | tài khoản service để **đọc** AD |
| `AD_USER_GROUPS` | group nhân viên, ngăn cách phẩy. Vd `ZP-IT,VN-IT资讯科技部` |

Chạy đồng bộ:
```powershell
python manage.py sync_ad_users                 # đồng bộ các group ở AD_USER_GROUPS
python manage.py sync_ad_users --groups ZP-IT --dry-run   # xem trước, không ghi DB
python manage.py sync_ad_users --no-deactivate # không khoá người đã rời group
```
- **Mã nhân viên = `sAMAccountName`** (vd `y260013`) → thành `username` trong ITTMS. Họ tên lấy từ `displayName` (bỏ tiền tố mã phòng ban). Tài khoản nguồn AD có cờ `ad_synced=True`, mật khẩu local "không dùng được" (đăng nhập qua LDAP).
- Người **rời group AD** → tài khoản bị **khoá** (`is_active=False`), giữ lại lịch sử công việc. Quay lại group → tự **mở lại**. Tài khoản **local** (manager/admin tạo tay) và **superuser** không bao giờ bị command đụng tới.
- User mới mặc định **role=employee**; nâng quyền Quản lý làm thủ công ở trang Quản lý người dùng (lần sync sau không hạ lại).
- Đặt `sync_ad_users` chạy định kỳ (Task Scheduler) để tự cập nhật người vào/ra.

## Tác vụ định kỳ (Task Scheduler / cron)

```powershell
# Nhắc nhở task sắp đến hạn
python manage.py send_deadline_reminders --days 1

# Gửi email báo cáo năng suất định kỳ cho các Manager
python manage.py send_report_email

# Sinh occurrence cho task lặp lại đã hoàn thành (bổ sung cho signal)
python manage.py spawn_recurring_tasks

# Đồng bộ nhân viên từ group AD (nếu bật AD trong .env)
python manage.py sync_ad_users
```

## Chạy test

```powershell
python manage.py test
```

## Triển khai production (Docker Compose — Linux)

Mô hình **gọn cho ~50 người**: 3 container — `web` (gunicorn), `db` (PostgreSQL 16),
`nginx` (phục vụ static/media + reverse proxy). Chạy HTTP nội bộ; bật HTTPS sau bằng
cách đổi vài biến `.env` (không sửa code).

```bash
# 1. Trên server (đã cài Docker + Docker Compose plugin), clone mã nguồn rồi:
cp .env.example .env

# 2. Sửa .env — tối thiểu:
#    DEBUG=False
#    SECRET_KEY=<chuỗi ngẫu nhiên mới, KHÔNG để "django-insecure-...">
#    DB_ENGINE=postgres
#    POSTGRES_PASSWORD=<mật khẩu mạnh>
#    ALLOWED_HOSTS=<ip-hoặc-domain-server>,localhost
#    CSRF_TRUSTED_ORIGINS=http://<ip-hoặc-domain-server>
#    (tùy chọn) EMAIL_BACKEND_MODE=smtp + EMAIL_*
#  Sinh SECRET_KEY:  python -c "import secrets;print(secrets.token_urlsafe(50))"

# 3. Build & chạy nền. Container web tự migrate + collectstatic khi khởi động.
docker compose up -d --build

# 4. Tạo tài khoản (chọn một):
docker compose exec web python manage.py seed_demo        # dữ liệu demo
docker compose exec web python manage.py createsuperuser  # tài khoản thật

# 5. Mở http://<ip-server>/  → đăng nhập.
```

Lệnh hữu ích: `docker compose logs -f web` (xem log ra stdout theo `LOG_LEVEL`),
`docker compose ps`, `docker compose down` (giữ dữ liệu trong volume `pgdata`).

### Bật HTTPS sau (khi có domain + chứng chỉ)
1. Lấy cert (vd certbot), mount vào nginx và bỏ comment block `listen 443` trong
   [`deploy/nginx.conf`](deploy/nginx.conf) (đã có sẵn mẫu).
2. Trong `.env` đặt: `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`,
   `CSRF_COOKIE_SECURE=True`, `SECURE_HSTS_SECONDS=31536000`, cập nhật
   `CSRF_TRUSTED_ORIGINS=https://...`.
3. `docker compose up -d` để áp dụng.

### Tác vụ định kỳ trên server
Mô hình gọn này dùng **cron của máy chủ** gọi vào container (django-q2/scheduler
thuộc lộ trình mở rộng `plan_500.md`). Ví dụ crontab:

```cron
0 7 * * * cd /srv/ittms && docker compose exec -T web python manage.py send_deadline_reminders --days 1
```

## Quản lý mã hóa (Windows)
`manage.py` đã ép `stdout/stderr` về UTF-8 để tránh `UnicodeEncodeError` khi
in/gửi nội dung tiếng Việt trên console code page cp1252.
