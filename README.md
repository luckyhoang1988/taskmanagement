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
#   -> manager / demo12345   và   nv1..nv5 / demo12345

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
| `manager` | `demo12345` | Quản lý |
| `nv1`..`nv5` | `demo12345` | Nhân viên |

## Vai trò & chức năng
- **Manager**: dashboard tổng quan (thống kê + cảnh báo quá hạn), tạo/sửa/xóa & giao việc, xem toàn bộ task, quản lý nhóm.
- **Employee**: xem việc được giao, cập nhật trạng thái & tiến độ. Không xem/sửa được việc của người khác (chặn 403).
- **Thông báo**: tự tạo + gửi email khi giao việc / đổi trạng thái (signals). Badge số chưa đọc trên navbar.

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
- **Task lặp lại (recurring)**: hằng ngày/tuần/tháng — tự sinh occurrence kế tiếp khi hoàn thành.
- **Webhook ngoài** (tương thích Slack incoming webhook): POST JSON khi tạo task / đổi trạng thái. Cấu hình trong Django admin → *Webhook*.

> Tích hợp Slack/Google Calendar/GitHub OAuth đầy đủ cần credentials & cấu hình ngoài → để Phase sau. Hiện dùng **outgoing webhook** (dán URL Slack incoming webhook vào admin là chạy).

## Tác vụ định kỳ (Task Scheduler / cron)

```powershell
# Nhắc nhở task sắp đến hạn
python manage.py send_deadline_reminders --days 1

# Gửi email báo cáo năng suất định kỳ cho các Manager
python manage.py send_report_email

# Sinh occurrence cho task lặp lại đã hoàn thành (bổ sung cho signal)
python manage.py spawn_recurring_tasks
```

## Chạy test

```powershell
python manage.py test
```

## Triển khai production (tóm tắt)
Trong `.env` đặt: `DEBUG=False`, `DB_ENGINE=postgres` (+ các biến `POSTGRES_*`),
`EMAIL_BACKEND_MODE=smtp` (+ `EMAIL_*`), `ALLOWED_HOSTS`, `SECRET_KEY` mới.
Sau đó `python manage.py collectstatic` và chạy qua Gunicorn + Nginx (Docker — Phase deploy).

## Quản lý mã hóa (Windows)
`manage.py` đã ép `stdout/stderr` về UTF-8 để tránh `UnicodeEncodeError` khi
in/gửi nội dung tiếng Việt trên console code page cp1252.
