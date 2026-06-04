from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from reports import stats
from tasks.signals import send_html_email

User = get_user_model()


class Command(BaseCommand):
    help = 'Gửi email báo cáo tổng quan cho tất cả Manager (chạy định kỳ qua cron/Task Scheduler).'

    def handle(self, *args, **options):
        summary = stats.overall_summary()
        productivity = stats.productivity_by_employee()
        managers = User.objects.filter(role=User.Role.MANAGER, is_active=True)
        sent = 0
        for manager in managers:
            send_html_email(
                '[ITTMS] Báo cáo năng suất định kỳ',
                'periodic_report',
                {'recipient': manager, 'summary': summary, 'productivity': productivity},
                manager,
            )
            sent += 1
        self.stdout.write(self.style.SUCCESS(f'Đã gửi báo cáo cho {sent} quản lý.'))
