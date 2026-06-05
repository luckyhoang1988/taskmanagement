# Kế hoạch: Mở rộng ITTMS lên quy mô doanh nghiệp (500 nhân viên, 20 phòng ban)

## Context

ITTMS hiện được thiết kế cho ~50 người **phẳng**: vai trò nhị phân manager/employee, **phân quyền toàn cục** ("quản lý" thấy *mọi* việc, nhân viên thấy việc của mình), `User.department` chỉ là **CharField tự do**, async gửi email/webhook bằng **thread daemon**, **không cache**, session lưu DB, search bằng `icontains`. Hai agent Explore đã xác minh các điểm này trong code.

Người dùng muốn mở rộng cho **500 nhân viên / 20 phòng ban**, triển khai **Linux + Docker**, làm **roadmap toàn diện** (cả cơ cấu/phân quyền lẫn hạ tầng/hiệu năng). Mục tiêu: trưởng phòng/leader chỉ thấy phạm vi phòng/nhóm mình; báo cáo theo phòng ban; hệ thống chịu tải ~500 người (đồng thời thực tế ~100–150) ổn định, gửi thông báo tin cậy, bảo mật production.

**Lưu ý về CLAUDE.md:** các ràng buộc "~50 người", "KHÔNG Celery", "ít phụ thuộc" được viết cho phạm vi cũ. Kế hoạch này **giữ** Django thuần + DTL + session auth (không SPA/DRF) nhưng **nới có ý thức**: bắt buộc PostgreSQL, thêm Redis (cache/session/queue) và **django-q2** (async + scheduler, KHÔNG phải Celery). Cần cập nhật CLAUDE.md tương ứng ở cuối.

---

## Quyết định kiến trúc (đã chốt)
- **Giữ**: Django thuần + DTL + Bootstrap + session auth. Không viết lại SPA.
- **DB**: PostgreSQL (đã có toggle `DB_ENGINE`) — bắt buộc ở prod.
- **Redis**: một service đa dụng → cache + session + broker hàng đợi.
- **Async + định kỳ**: **django-q2** (Redis broker). Thay thread daemon mong manh và thay OS cron (django-q có Scheduler quản trong admin). Nhẹ hơn Celery nhiều, đúng tinh thần "ít phụ thuộc".
- **Phân quyền theo phạm vi**: mở rộng Group+Permission gốc Django bằng **model Department/Team + helper lọc queryset theo phạm vi** (KHÔNG dùng django-guardian object-level nặng nề).
- **Deploy**: Docker Compose trên Linux (web=Gunicorn, worker=qcluster, nginx, postgres, redis).

---

## Phase 1 — Nền hạ tầng (làm trước, bật mọi thứ sau)

### 1.1 Production settings hardening — `taskmanager/settings.py`
- `DEBUG` mặc định **False** ở prod; **bắt buộc đổi `SECRET_KEY`** (raise nếu còn key insecure khi `DEBUG=False`); `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` từ env.
- Bật `SECURE_HSTS_*`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_PROXY_SSL_HEADER` (sau nginx).
- Thêm `GZipMiddleware` + `whitenoise` (hoặc để nginx phục vụ static); `STATICFILES_STORAGE` nén.
- `LOGGING` ra stdout (Docker).

### 1.2 Redis cache + session — `settings.py`, `requirements.txt`
- `CACHES` → Redis; `SESSION_ENGINE = cache`, `SESSION_CACHE_ALIAS='default'`.
- Thêm dep: `redis`, `django-redis` (hoặc backend redis built-in).
- `DATABASES['default']`: `CONN_MAX_AGE=600`, `conn_health_checks=True`; PgBouncer trong compose cho pooling thật.

### 1.3 django-q2 thay thread + cron
- Dep `django-q2`; add `'django_q'` vào `INSTALLED_APPS`; `Q_CLUSTER` dùng Redis.
- **Sửa `tasks/async_utils.py`**: `run_async` → enqueue `django_q.tasks.async_task` khi bật; vẫn chạy đồng bộ khi `RUNNING_TESTS`/`ASYNC_NOTIFICATIONS=False`. Giữ nguyên API nên `tasks/signals.py` không phải đổi nhiều.
- Chuyển 4 management command định kỳ (`send_deadline_reminders`, `send_report_email`, `spawn_recurring_tasks`, + `cleanup_notifications` mới) sang **django-q Schedule** (tạo bằng data migration/command) — bỏ phụ thuộc OS cron.
- Worker: `python manage.py qcluster` (1 service riêng trong compose).

### 1.4 Docker Compose (Linux)
- `Dockerfile` (python 3.14-slim, gunicorn). `docker-compose.yml`: services **web** (gunicorn), **worker** (qcluster), **nginx** (static + reverse proxy), **db** (postgres), **redis**. Volume cho media + static; `.env`-driven; `collectstatic` ở entrypoint.

---

## Phase 2 — Cơ cấu tổ chức & phân quyền theo phạm vi (chức năng cốt lõi)

### 2.1 Model Department/Team — `accounts/models.py`
- `Department`: `name`, `code` (unique), `head` (FK User null), `is_active`, `parent` (self FK null — hỗ trợ phòng/ban con nếu cần).
- (Tuỳ chọn) `Team`: thuộc Department, có `lead` (FK User). Giai đoạn đầu có thể coi Team = sub-Department để đơn giản.
- `User`: đổi `department` CharField → **FK `Department`** (giữ `position`); thêm `team` (FK null).
- **Data migration**: tạo Department từ các chuỗi `department` distinct hiện có, map user sang FK; tạo group "Trưởng phòng".

### 2.2 Phạm vi quyền — `accounts/permissions.py`, `accounts/models.py`, `accounts/signals.py`
- Thêm capability `tasks.manage_department` (quản việc trong phòng mình). Tái dùng `manage_team` cho leader.
- **Helper trên User**: `task_scope_q()` trả `Q` lọc Task theo phạm vi:
  - có `tasks.manage_tasks` (admin toàn cục) → tất cả;
  - là `Department.head` hoặc có `manage_department` → Task có assignee/created_by thuộc phòng;
  - là team lead → Task của thành viên nhóm;
  - còn lại → `assignees=user`.
- `_can_view_task(user, task)` (trong `tasks/views.py`) mở rộng: cho phép theo phạm vi phòng/nhóm.
- Signal: khi user được đặt làm `Department.head` → tự thêm group "Trưởng phòng" (giống `sync_manager_group` hiện có).

### 2.3 Refactor views dùng helper phạm vi — `tasks/views.py`, `accounts/views.py`
Thay mẫu nhị phân `if has_perm('manage_tasks'): all else assignees=user` bằng `Task.objects.filter(request.user.task_scope_q()).distinct()` tại: `task_list`, `manager_dashboard`, `kanban`, `calendar_feed`, `team`, `task_bulk_action` (chặn thao tác ngoài phạm vi). `accounts/views.py:user_list`: trưởng phòng chỉ thấy user phòng mình; thêm **dropdown chọn phòng ban** (thay text search) cho admin.

### 2.4 Báo cáo theo phòng ban — `reports/stats.py`, `reports/views.py`, template
- Các hàm stats nhận tham số `scope`/`department` (mặc định toàn cục cho admin, tự giới hạn cho trưởng phòng).
- Thêm `productivity_by_department()` (rollup theo phòng) + bộ lọc phòng ban trên dashboard và export Excel/PDF.

---

## Phase 3 — Hiệu năng & dữ liệu lớn

### 3.1 Index & gộp truy vấn — `tasks/models.py`, `reports/stats.py`, `tasks/views.py`
- Composite index Task: `(status, deadline)`, `(created_by, status)`, `(completed_at)`; index FK phòng ban.
- Gộp `_status_counts` (đang gọi `.count()` ~6 lần) và `overall_summary` thành **một truy vấn** `aggregate(Count(..., filter=Q(...)))`.

### 3.2 Cache số liệu & badge — `tasks/context_processors.py`, reports
- Cache đếm thông báo chưa đọc theo user trong Redis (TTL ~60s, invalidate khi tạo notification) — bỏ truy vấn `COUNT` mỗi request.
- Cache kết quả dashboard/report (TTL 60–120s).

### 3.3 Dọn dữ liệu thông báo — command mới + Schedule
- `cleanup_notifications --days 90` (xoá/lưu trữ notification cũ); cân nhắc archival cho `TaskActivity`. Chạy qua django-q Schedule.

### 3.4 Full-text search (PostgreSQL) — `tasks/views.py`
- Thay `icontains` bằng `pg_trgm`/`SearchVector` + GIN index trên `title`/`description` để search nhanh khi bảng task lớn.

---

## Phase 4 — Onboarding & vận hành
- Lệnh import user hàng loạt từ CSV (kèm phòng ban) cho 500 nhân viên; hoặc bulk trong admin.
- (Ghi nhận Phase sau) SSO/LDAP/AD cho đăng nhập tập trung; Sentry giám sát lỗi; rate limiting; read replica nếu báo cáo nặng.

---

## Thứ tự triển khai (giảm rủi ro)
1. **Phase 1** (hạ tầng) trước — Postgres/Redis/django-q/Docker/bảo mật: nền cho mọi thứ, ít đụng nghiệp vụ.
2. **Phase 2** (cơ cấu + phạm vi quyền) — thay đổi nghiệp vụ lớn nhất, cần test kỹ.
3. **Phase 3** (hiệu năng) — tinh chỉnh khi đã có Redis + dữ liệu thật.
4. **Phase 4** — onboarding.

## Các file chính sẽ đụng
- `taskmanager/settings.py` — cache/session/redis/security/django-q/logging.
- `requirements.txt` — `redis`, `django-redis`, `django-q2`, `whitenoise`, (`django-pgtrgm` không cần — dùng `django.contrib.postgres`).
- `accounts/models.py`, `accounts/permissions.py`, `accounts/signals.py`, `accounts/views.py`, `accounts/forms.py` — Department/Team, phạm vi quyền.
- `tasks/models.py` (index), `tasks/views.py` (scope helper), `tasks/async_utils.py` (django-q), `tasks/context_processors.py` (cache badge), `tasks/management/commands/cleanup_notifications.py` (mới).
- `reports/stats.py`, `reports/views.py` + templates — báo cáo theo phòng ban.
- `Dockerfile`, `docker-compose.yml`, `nginx.conf` — mới.
- Migrations: Department/Team + User.department FK (+ data migration), index, schedules.
- `CLAUDE.md`, `README.md`, `.env.example` — cập nhật quy mô, deps, biến môi trường.

## Kiểm thử (end-to-end)
1. `makemigrations` + `migrate` (qua venv python) — gồm data migration phòng ban.
2. **Test phạm vi quyền** (mới, `tasks/tests.py`/`accounts/tests.py`): trưởng phòng chỉ thấy task phòng mình; team lead thấy nhóm; nhân viên thấy việc mình; admin thấy tất cả; chặn thao tác/bulk ngoài phạm vi; báo cáo bị giới hạn đúng.
3. **Test hiệu năng**: `assertNumQueries` cho dashboard + badge (xác nhận đã gộp/cache); test `cleanup_notifications`; django-q chạy **đồng bộ** trong test (`Q_CLUSTER['sync']=True` hoặc `RUNNING_TESTS`).
4. `manage.py check --deploy` sạch; `manage.py test` **xanh toàn bộ**.
5. **Tải thử** (locust/k6) ~100–150 user đồng thời trên stack Docker: kiểm cache hit, không cạn kết nối DB, worker tiêu thụ hàng đợi.
6. Smoke production: `docker compose up`, đăng nhập trưởng phòng/nhân viên, tạo việc → email vào hàng đợi → worker gửi.

## Ngoài phạm vi (Phase sau)
SSO/LDAP/AD; giám sát Prometheus/Grafana/Sentry; read replica; rate limiting; CDN cho static.
