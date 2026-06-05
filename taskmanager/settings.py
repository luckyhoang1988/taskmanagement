"""
Django settings for taskmanager project (ITTMS).

Cấu hình đọc từ biến môi trường (.env). Mặc định chạy dev với SQLite +
email console backend. Production đổi qua .env (DB_ENGINE=postgres, ...).
"""

from pathlib import Path

from dotenv import load_dotenv
import os
import sys

BASE_DIR = Path(__file__).resolve().parent.parent

# True khi đang chạy `manage.py test` (để gửi thông báo đồng bộ, assert outbox ổn định)
RUNNING_TESTS = 'test' in sys.argv

# Nạp biến môi trường từ file .env (nếu có)
load_dotenv(BASE_DIR / '.env')


def env_bool(key, default=False):
    return os.getenv(key, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(key, default=''):
    raw = os.getenv(key, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


# --- Cơ bản ---
SECRET_KEY = os.getenv(
    'SECRET_KEY',
    'django-insecure-2l!olnlw690j-+^(0l$%r_j@j6=ooods&%n5_5xzy0ky0l_d6r',
)
DEBUG = env_bool('DEBUG', True)
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', '127.0.0.1,localhost')


# --- Apps ---
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Local apps
    'accounts',
    'tasks',
    'reports',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.gzip.GZipMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'taskmanager.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'tasks.context_processors.notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'taskmanager.wsgi.application'


# --- Database (SQLite dev / PostgreSQL production) ---
if os.getenv('DB_ENGINE', 'sqlite').strip().lower() == 'postgres':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('POSTGRES_DB', 'taskmanager'),
            'USER': os.getenv('POSTGRES_USER', 'taskmanager'),
            'PASSWORD': os.getenv('POSTGRES_PASSWORD', ''),
            'HOST': os.getenv('POSTGRES_HOST', '127.0.0.1'),
            'PORT': os.getenv('POSTGRES_PORT', '5432'),
            'CONN_MAX_AGE': 60,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# --- Custom user model ---
AUTH_USER_MODEL = 'accounts.User'


# --- Active Directory (LDAP) ---
# Đồng bộ nhân viên từ group AD (command sync_ad_users) + cho đăng nhập bằng mật khẩu AD.
# Để trống AD_SERVER/AD_DOMAIN -> tắt hoàn toàn (chỉ dùng tài khoản local).
AD_SERVER = os.getenv('AD_SERVER', '')            # vd ldap://dc.bestpacific.com
AD_DOMAIN = os.getenv('AD_DOMAIN', '')            # vd bestpacific.com (ghép UPN khi đăng nhập)
AD_BASE_DN = os.getenv('AD_BASE_DN', '')          # vd DC=bestpacific,DC=com
AD_BIND_DN = os.getenv('AD_BIND_DN', '')          # tài khoản service để đọc AD (UPN hoặc DN)
AD_BIND_PASSWORD = os.getenv('AD_BIND_PASSWORD', '')
AD_USER_GROUPS = env_list('AD_USER_GROUPS', '')   # group nhân viên, vd ZP-IT,VN-IT资讯科技部
# Lọc username sync (loại tài khoản service/hệ thống lẫn trong group). Để trống = không lọc.
# Vd '^[a-z]\\d{6}$' = đúng dạng mã nhân viên (1 chữ + 6 số) như v260154, y240789.
AD_USERNAME_REGEX = os.getenv('AD_USERNAME_REGEX', '')
AD_ENABLED = bool(AD_SERVER and AD_DOMAIN)

# Thử AD trước (cho tài khoản ad_synced), rồi rơi xuống mật khẩu local cho manager/admin.
AUTHENTICATION_BACKENDS = [
    'accounts.auth_backends.ADBackend',
    'django.contrib.auth.backends.ModelBackend',
]


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# --- Internationalization ---
LANGUAGE_CODE = 'vi'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True


# --- Static files ---
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# --- Media (file đính kèm) ---
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'
# Giới hạn dung lượng upload trong bộ nhớ (mặc định Django đủ cho file nhỏ)
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10 MB

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# --- Auth redirects ---
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'tasks:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'


# --- Email ---
if os.getenv('EMAIL_BACKEND_MODE', 'console').strip().lower() == 'smtp':
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.getenv('EMAIL_HOST', '')
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
    EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'ITTMS <no-reply@ittms.local>')


# --- App config ---
DEADLINE_REMINDER_DAYS = int(os.getenv('DEADLINE_REMINDER_DAYS', '1'))

# Gửi email/webhook thông báo ngoài luồng request (thread daemon) để không chặn request.
# Khi chạy test thì luôn đồng bộ để assert mail.outbox ổn định.
ASYNC_NOTIFICATIONS = env_bool('ASYNC_NOTIFICATIONS', True) and not RUNNING_TESTS


# --- Production hardening ---
# Chỉ siết khi prod (DEBUG=False). Dev (DEBUG=True) giữ nguyên, các guard không kích hoạt.
#
# Bật HTTPS sau này: trong .env đặt SECURE_SSL_REDIRECT=True, SESSION_COOKIE_SECURE=True,
# CSRF_COOKIE_SECURE=True, SECURE_HSTS_SECONDS=31536000 — KHÔNG cần sửa file này.
if not DEBUG:
    # Ép đổi SECRET_KEY trước khi chạy prod — không cho phép key insecure mặc định.
    if SECRET_KEY.startswith('django-insecure-'):
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            'Đặt SECRET_KEY mới trong .env khi DEBUG=False '
            '(không được dùng key insecure mặc định ở production).'
        )

# Origin tin cậy cho CSRF (vd http://ittms.cty.local). Bắt buộc khi truy cập qua domain.
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS', '')

# Đứng sau nginx/load-balancer terminate TLS: tin header để Django biết request là HTTPS.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Cờ bảo mật bật theo env. Mặc định False/0 để không phá HTTP nội bộ (chưa có HTTPS).
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', False)
SESSION_COOKIE_SECURE = env_bool('SESSION_COOKIE_SECURE', False)
CSRF_COOKIE_SECURE = env_bool('CSRF_COOKIE_SECURE', False)
SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0

# Luôn bật — an toàn cả khi chạy HTTP.
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'


# --- Logging (ra stdout để Docker thu log) ---
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '[{asctime}] {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'stream': sys.stdout,
            'formatter': 'simple',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('LOG_LEVEL', 'INFO').strip().upper(),
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('LOG_LEVEL', 'INFO').strip().upper(),
            'propagate': False,
        },
    },
}
