"""Đồng bộ nhóm quyền của user theo role.

`role` đóng vai trò preset: user role=manager luôn thuộc nhóm "Quản lý" (nhóm này
giữ toàn bộ capability permissions), employee thì không. Quyền chi tiết cấp thêm
cho từng employee đi qua user_permissions nên không bị signal này đụng tới.
"""

from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User
from .permissions import MANAGER_GROUP


@receiver(post_save, sender=User)
def sync_manager_group(sender, instance, **kwargs):
    """Thêm/gỡ user khỏi nhóm "Quản lý" tùy theo role."""
    try:
        group = Group.objects.get(name=MANAGER_GROUP)
    except Group.DoesNotExist:
        # Nhóm chưa được tạo (vd trước khi chạy data migration) → bỏ qua.
        return
    if instance.role == User.Role.MANAGER:
        instance.groups.add(group)
    else:
        instance.groups.remove(group)
