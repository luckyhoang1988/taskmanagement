# CLAUDE.md — Rules cho dự án ITTMS

Hệ thống Quản lý Công việc đội IT (IT Team Task Management System). Đọc file này trước khi sửa code.

## Ngữ cảnh & ngôn ngữ
- UI, label, message, docstring, comment, commit dùng **tiếng Việt**. Tên biến/hàm/class dùng tiếng Anh.
- Người dùng nội bộ ~50 (1 Manager + 49 Employee). Ưu tiên **đơn giản, ít phụ thuộc**.

## Stack & môi trường
- **Django 6.0** trên **Python 3.14** (KHÔNG hạ xuống Django 4.2 — không tương thích 3.14).
- Virtualenv tại `venv/`. Luôn chạy qua: `venv\Scripts\python.exe manage.py ...`
- DB: **SQLite** khi dev (mặc định), **PostgreSQL** khi production — chuyển bằng `DB_ENGINE` trong `.env`.
- Cấu hình đọc từ `.env` qua `python-dotenv` (xem `.env.example`). KHÔNG hardcode secret/đường dẫn.

## Kiến trúc (đã chốt — đừng đổi hướng)
- **Django thuần**: session auth + **DTL template server-rendered** + Bootstrap 5. KHÔNG dùng DRF/JWT/SPA. KHÔNG dùng Jinja2.
- Chỉ dùng AJAX + `JsonResponse` cho vài điểm động (Kanban kéo-thả, calendar feed).
- 3 app: `accounts` (User custom + auth), `tasks` (nghiệp vụ chính), `reports` (báo cáo + export).
- Custom user: `AUTH_USER_MODEL = 'accounts.User'` (có `role` manager/employee). Dùng `request.user.is_manager`.

## Quy ước code
- **Phân quyền**: view của Manager dùng `@manager_required` (trong `tasks/decorators.py`). Employee chỉ thao tác task `assigned_to` chính mình — kiểm tra rõ ràng, raise `PermissionDenied` nếu vi phạm.
- **Thông báo & side-effect** đặt trong `tasks/signals.py` (post_save/pre_save), KHÔNG nhồi vào view. Email dùng `send_html_email(subject, template, ctx, recipient)` + tôn trọng `NotificationPreference` qua `pref_allows(user, attr)`.
- **Email** có cặp template `templates/emails/<tên>.html` + `.txt`. Backend: `console` khi dev, `smtp` khi prod.
- **Tác vụ định kỳ** viết bằng management command (KHÔNG dùng Celery): `send_deadline_reminders`, `send_report_email`, `spawn_recurring_tasks`, `seed_demo`.
- Query danh sách/dashboard phải `select_related`/`prefetch_related` + annotate, tránh N+1.
- CSS theme tím: `--purple #7B68EE`, lavender `#E8E4F3` (xem `static/css/style.css`). Bo góc 16–20px.
- Template tái sử dụng đặt tên `_partial.html` (vd `tasks/_task_table.html`).

## Windows / UTF-8
- `manage.py` đã ép `stdout/stderr` về UTF-8 để tránh `UnicodeEncodeError` tiếng Việt (console cp1252) — KHÔNG xóa đoạn này. Nếu chạy script khác in tiếng Việt, set `$env:PYTHONUTF8="1"`.

## Bắt buộc khi thêm/sửa tính năng
1. Thêm/sửa model → `makemigrations` + `migrate` (qua venv python).
2. Viết test trong `tasks/tests.py` hoặc `reports/tests.py` cho mọi nhánh nghiệp vụ + phân quyền.
3. Chạy `manage.py check` và `manage.py test` — phải **xanh toàn bộ** trước khi coi là xong.
4. Cập nhật `README.md` nếu thêm command/tính năng/biến môi trường mới.

## Lệnh hay dùng (PowerShell)
```powershell
$py = "venv\Scripts\python.exe"
& $py manage.py migrate
& $py manage.py seed_demo          # tạo manager/demo12345 + nv1..nv5/demo12345
& $py manage.py runserver
& $py manage.py test
```

## Ngoài phạm vi hiện tại (Phase sau)
Tích hợp Slack/Google Calendar/GitHub OAuth đầy đủ (cần credentials); đóng gói Docker/Nginx production. Hiện đã có outgoing webhook (`WebhookEndpoint`) thay cho tích hợp Slack.
