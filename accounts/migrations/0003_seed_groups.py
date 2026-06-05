"""Tạo 2 nhóm quyền mặc định + gán capability + backfill manager hiện có.

Tự tạo các Permission (không phụ thuộc post_migrate) để chắc chắn tồn tại ngay
trong lần migrate này. Idempotent — chạy lại không nhân đôi.
"""

from django.db import migrations

# Bản chụp dữ liệu (migration phải tự chứa, không import accounts.permissions).
CAPABILITIES = [
    ('accounts', 'user', 'manage_users', 'Quản lý người dùng & phân quyền'),
    ('tasks', 'task', 'manage_tasks', 'Quản lý công việc của mọi người'),
    ('tasks', 'task', 'manage_team', 'Xem thông tin nhóm'),
    ('tasks', 'task', 'view_reports', 'Xem & xuất báo cáo'),
    ('tasks', 'project', 'manage_projects', 'Quản lý dự án'),
]
MANAGER_GROUP = 'Quản lý'
EMPLOYEE_GROUP = 'Nhân viên'


def seed_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    User = apps.get_model('accounts', 'User')

    perms = []
    for app_label, model, codename, name in CAPABILITIES:
        ct, _ = ContentType.objects.get_or_create(app_label=app_label, model=model)
        perm, _ = Permission.objects.get_or_create(
            content_type=ct, codename=codename, defaults={'name': name}
        )
        perms.append(perm)

    manager_group, _ = Group.objects.get_or_create(name=MANAGER_GROUP)
    manager_group.permissions.add(*perms)
    Group.objects.get_or_create(name=EMPLOYEE_GROUP)

    # Backfill: mọi user role=manager hiện có vào nhóm "Quản lý".
    for user in User.objects.filter(role='manager'):
        user.groups.add(manager_group)


def unseed_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name__in=[MANAGER_GROUP, EMPLOYEE_GROUP]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_alter_user_options'),
        ('tasks', '0004_alter_project_options_alter_task_options'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        migrations.RunPython(seed_groups, unseed_groups),
    ]
