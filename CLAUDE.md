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
- Custom user: `AUTH_USER_MODEL = 'accounts.User'` (có `role` manager/employee). `is_manager` chỉ để hiển thị; phân quyền dựa trên permission (xem Quy ước code).

## Quy ước code
- **Phân quyền (per-permission)**: dùng Group + Permission gốc Django. 5 capability ở `accounts/permissions.py` (`accounts.manage_users`, `tasks.manage_tasks`/`manage_team`/`view_reports`, `tasks.manage_projects`). `role` là preset — signal `accounts/signals.py` đồng bộ manager vào nhóm "Quản lý". View cần quyền bọc `@permission_required_ittms('app.codename')` (trong `tasks/decorators.py`); phạm vi "xem mọi việc" kiểm tra `has_perm('tasks.manage_tasks')`; template dùng `{% if perms.app.codename %}`. Employee chỉ thao tác task mình nằm trong danh sách `assignees` (Task.is_assignee) — raise `PermissionDenied` nếu vi phạm. Trang quản trị user: `accounts:user_list` (cần `accounts.manage_users`).
- **Người thực hiện = nhiều người**: `Task.assignees` là **ManyToMany** (1 việc giao nhiều nhân viên), related_name `assigned_tasks`. Vì M2M chưa sẵn trong `post_save`, thông báo "được giao" đi qua `m2m_changed` (`on_assignees_changed`). View gán `task._actor = request.user` trước khi save để signal ghi đúng người đổi trạng thái. Lọc/đếm qua M2M nhớ `.distinct()`. Dùng helper `task.assignee_names()` để hiển thị.
- **Thông báo & side-effect** đặt trong `tasks/signals.py` (post_save/pre_save), KHÔNG nhồi vào view. Email dùng `send_html_email(subject, template, ctx, recipient)` + tôn trọng `NotificationPreference` qua `pref_allows(user, attr)`.
- **Email** có cặp template `templates/emails/<tên>.html` + `.txt`. Backend: `console` khi dev, `smtp` khi prod.
- **Tác vụ định kỳ** viết bằng management command (KHÔNG dùng Celery): `send_deadline_reminders`, `send_report_email`, `spawn_recurring_tasks`, `seed_demo`, `sync_ad_users`.
- **Active Directory (AD/LDAP)**: bật bằng `AD_*` trong `.env` (tắt khi để trống). Truy vấn LDAP gói trong `accounts/ad.py` (thư viện `ldap3`), KHÔNG rải ra view/command. Mã NV = `sAMAccountName` → `username`. Command `sync_ad_users` tạo/cập nhật/khoá User nguồn AD (cờ `User.ad_synced`, mặc định `role=employee`, mật khẩu local `set_unusable_password`); lọc service account qua `AD_USERNAME_REGEX`. Đăng nhập bằng mật khẩu AD qua `accounts/auth_backends.py:ADBackend` (đầu `AUTHENTICATION_BACKENDS`), tài khoản local rơi xuống `ModelBackend`. Test phải mock `get_ad_members`/`check_credentials`.
- Query danh sách/dashboard phải `select_related`/`prefetch_related` + annotate, tránh N+1.
- **Phân trang**: trang danh sách có lọc dùng `Paginator` + truyền `filter_qs` xuống template (view: `params = request.GET.copy(); params.pop('page', None); filter_qs = params.urlencode()`). Link trang ghép `?page=N&{{ filter_qs }}` để **giữ trọn bộ lọc** khi chuyển trang (xem `task_list`, `user_list`). KHÔNG ghép tay từng tham số lọc.
- CSS theme tím: `--purple #7B68EE`, lavender `#E8E4F3` (xem `static/css/style.css`). Bo góc 16–20px.
- Template tái sử dụng đặt tên `_partial.html` (vd `tasks/_task_table.html`).

## Windows / UTF-8
- `manage.py` đã ép `stdout/stderr` về UTF-8 để tránh `UnicodeEncodeError` tiếng Việt (console cp1252) — KHÔNG xóa đoạn này. Nếu chạy script khác in tiếng Việt, set `$env:PYTHONUTF8="1"`.

## Bắt buộc khi thêm/sửa tính năng
1. Thêm/sửa model → `makemigrations` + `migrate` (qua venv python).
2. Viết test trong `tasks/tests.py`, `reports/tests.py` hoặc `accounts/tests.py` (auth/AD/phân quyền) cho mọi nhánh nghiệp vụ + phân quyền.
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

## Triển khai production (đã chạy thật)
Server Ubuntu, deploy bằng **Docker Compose** (`docker-compose.yml`: web Django+gunicorn / nginx / postgres:16) — KHÔNG dùng venv. Cập nhật: `git pull origin main` → `docker compose build web` (khi `requirements.txt` đổi) → `docker compose up -d` → `docker compose exec -T web python manage.py migrate`. `.env` production nằm trên server (ngoài git). Đồng bộ AD trên server chạy qua **cron** gọi `docker compose exec -T web python manage.py sync_ad_users` (server để UTC — quy đổi giờ VN UTC+7).

## Ngoài phạm vi hiện tại (Phase sau)
Tích hợp Slack/Google Calendar/GitHub OAuth đầy đủ (cần credentials). Hiện đã có outgoing webhook (`WebhookEndpoint`) thay cho tích hợp Slack. **Đã làm**: đồng bộ + đăng nhập Active Directory (LDAP); đóng gói Docker/Nginx production.
