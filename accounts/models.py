from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Người dùng hệ thống ITTMS, mở rộng từ AbstractUser của Django.

    Mỗi user có vai trò Manager (giao việc, xem toàn bộ) hoặc Employee
    (chỉ xem & cập nhật task được giao cho mình).
    """

    class Role(models.TextChoices):
        MANAGER = 'manager', 'Quản lý'
        EMPLOYEE = 'employee', 'Nhân viên'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
        verbose_name='Vai trò',
    )
    department = models.CharField('Phòng ban', max_length=100, blank=True)
    position = models.CharField('Chức vụ', max_length=100, blank=True)
    phone = models.CharField('Số điện thoại', max_length=20, blank=True)

    # True khi tài khoản được tạo/đồng bộ từ Active Directory (command sync_ad_users).
    # Dùng để: (1) đăng nhập qua LDAP thay vì mật khẩu local, (2) chỉ khoá đúng các
    # tài khoản nguồn AD khi họ rời group — không đụng tới manager/admin local.
    ad_synced = models.BooleanField('Đồng bộ từ AD', default=False)

    # Các quyền chi tiết (capability) toàn hệ thống — xem accounts/permissions.py.
    # 'manage_users' được khai báo tại đây vì gắn với model User; các quyền còn lại
    # gắn vào model tasks.Task / tasks.Project.
    class Meta:
        verbose_name = 'Người dùng'
        verbose_name_plural = 'Người dùng'
        permissions = [
            ('manage_users', 'Quản lý người dùng & phân quyền'),
        ]

    @property
    def is_manager(self):
        return self.role == self.Role.MANAGER

    def display_name(self):
        full = self.get_full_name()
        return full or self.username

    def __str__(self):
        return f'{self.display_name()} ({self.get_role_display()})'
