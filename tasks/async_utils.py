"""Tiện ích chạy tác vụ phụ (gửi email, gọi webhook) ngoài luồng request.

Theo CLAUDE.md: KHÔNG dùng Celery. Với đội ~50 người, một thread daemon là đủ
để không chặn request khi gửi email/HTTP. Các tác vụ truyền vào KHÔNG được ghi
DB (chỉ SMTP/HTTP) để an toàn với SQLite + đa luồng.

Khi ``ASYNC_NOTIFICATIONS = False`` (mặc định trong test) thì chạy đồng bộ để
assert outbox ổn định.
"""
import threading

from django.conf import settings


def run_async(func, *args, **kwargs):
    """Chạy ``func`` trong thread daemon, hoặc đồng bộ khi tắt async."""
    if getattr(settings, 'ASYNC_NOTIFICATIONS', True):
        threading.Thread(
            target=func, args=args, kwargs=kwargs, daemon=True
        ).start()
    else:
        func(*args, **kwargs)
