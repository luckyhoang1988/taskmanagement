from datetime import timedelta
import random

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from tasks.models import Task

User = get_user_model()


class Command(BaseCommand):
    help = 'Tạo dữ liệu demo: 1 manager + vài employee + task mẫu.'

    def add_arguments(self, parser):
        parser.add_argument('--employees', type=int, default=5, help='Số nhân viên demo.')
        parser.add_argument('--tasks', type=int, default=20, help='Số task demo.')

    def handle(self, *args, **options):
        # Manager (role=manager → tự vào nhóm "Quản lý" có đủ quyền, KHÔNG cần is_staff
        # vì dùng trang quản trị tiếng Việt thay cho Django admin)
        manager, created = User.objects.get_or_create(
            username='manager',
            defaults={
                'first_name': 'Hoàng',
                'last_name': 'Trưởng',
                'email': 'manager@ittms.local',
                'role': User.Role.MANAGER,
                'department': 'IT',
                'position': 'Trưởng nhóm',
            },
        )
        if created:
            manager.set_password('demo12345')
            manager.save()
            self.stdout.write(self.style.SUCCESS('Tạo manager: manager / demo12345'))

        # Superuser kỹ thuật (truy cập Django admin /admin/) — tách khỏi Manager nghiệp vụ
        if not User.objects.filter(username='admin').exists():
            admin = User.objects.create_superuser(
                username='admin', email='admin@ittms.local', password='demo12345',
                first_name='Quản trị', last_name='Hệ thống', role=User.Role.MANAGER,
            )
            self.stdout.write(self.style.SUCCESS('Tạo superuser: admin / demo12345'))

        # Employees
        employees = []
        for i in range(1, options['employees'] + 1):
            emp, created = User.objects.get_or_create(
                username=f'nv{i}',
                defaults={
                    'first_name': f'Nhân viên',
                    'last_name': f'{i}',
                    'email': f'nv{i}@ittms.local',
                    'role': User.Role.EMPLOYEE,
                    'department': 'IT',
                },
            )
            if created:
                emp.set_password('demo12345')
                emp.save()
            employees.append(emp)
        self.stdout.write(self.style.SUCCESS(f'Có {len(employees)} nhân viên (nv1..nvN / demo12345)'))

        # Tasks
        priorities = [c[0] for c in Task.Priority.choices]
        statuses = [c[0] for c in Task.Status.choices]
        now = timezone.now()
        created_count = 0
        for i in range(1, options['tasks'] + 1):
            # Một vài việc giao cho nhiều người để demo tính năng
            assignees = random.sample(employees, k=min(random.randint(1, 2), len(employees)))
            status = random.choice(statuses)
            # Một số task quá hạn để demo cảnh báo
            offset_days = random.randint(-5, 14)
            task = Task.objects.create(
                title=f'Công việc demo #{i}',
                description=f'Mô tả chi tiết cho công việc demo số {i}.',
                priority=random.choice(priorities),
                status=status,
                created_by=manager,
                deadline=now + timedelta(days=offset_days, hours=random.randint(0, 8)),
                progress_percentage=100 if status == Task.Status.DONE else random.choice([0, 25, 50, 75]),
            )
            task.assignees.set(assignees)
            created_count += 1

        self.stdout.write(self.style.SUCCESS(f'Đã tạo {created_count} task demo.'))
        self.stdout.write(self.style.WARNING('Đăng nhập: manager / demo12345  hoặc  nv1 / demo12345'))
