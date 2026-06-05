"""Backend xác thực qua Active Directory cho tài khoản đồng bộ từ AD.

Chỉ xử lý user `ad_synced=True` còn hoạt động: bind thử lên AD bằng mật khẩu người
dùng nhập. Tài khoản local (manager/admin tạo tay) KHÔNG đi qua đây — trả None để
Django rơi xuống ModelBackend (mật khẩu local). Backend này không tự tạo user: phải
chạy command sync_ad_users trước để có bản ghi.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import BaseBackend

from .ad import check_credentials

User = get_user_model()


class ADBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not getattr(settings, 'AD_ENABLED', False) or not username or not password:
            return None
        username = username.strip().lower()
        try:
            user = User.objects.get(username=username, ad_synced=True, is_active=True)
        except User.DoesNotExist:
            return None
        if not check_credentials(username, password):
            return None
        return user

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
