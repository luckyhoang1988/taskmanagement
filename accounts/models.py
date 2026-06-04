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

    class Meta:
        verbose_name = 'Người dùng'
        verbose_name_plural = 'Người dùng'

    @property
    def is_manager(self):
        return self.role == self.Role.MANAGER

    def display_name(self):
        full = self.get_full_name()
        return full or self.username

    def __str__(self):
        return f'{self.display_name()} ({self.get_role_display()})'
