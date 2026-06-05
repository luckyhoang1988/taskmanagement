from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        # Đăng ký signal đồng bộ nhóm quyền theo role.
        from . import signals  # noqa: F401
