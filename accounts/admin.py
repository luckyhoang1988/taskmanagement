from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'display_name', 'email', 'role', 'department', 'is_active')
    list_filter = ('role', 'department', 'is_active', 'is_staff')
    search_fields = ('username', 'first_name', 'last_name', 'email')

    # Bổ sung các trường tùy chỉnh vào form chỉnh sửa user của Django admin
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Thông tin ITTMS', {'fields': ('role', 'department', 'position', 'phone')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Thông tin ITTMS', {'fields': ('role', 'department', 'position', 'phone', 'email')}),
    )
