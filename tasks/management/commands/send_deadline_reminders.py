from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from tasks.models import Task, TaskNotification
from tasks.signals import pref_allows, send_html_email


class Command(BaseCommand):
    help = 'Gửi nhắc nhở cho các task sắp đến hạn (chạy bằng cron / Task Scheduler).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=settings.DEADLINE_REMINDER_DAYS,
            help='Số ngày trước deadline để nhắc (mặc định lấy từ settings).',
        )

    def handle(self, *args, **options):
        days = options['days']
        now = timezone.now()
        window_end = now + timedelta(days=days)

        # Task chưa hoàn thành, deadline rơi vào khoảng [now, now+days]
        tasks = Task.objects.filter(
            deadline__gte=now,
            deadline__lte=window_end,
        ).exclude(status=Task.Status.DONE).prefetch_related('assignees')

        sent = 0
        for task in tasks:
            # Nhắc cho từng người được giao
            for assignee in task.assignees.all():
                # Tránh gửi trùng trong ngày
                already = TaskNotification.objects.filter(
                    task=task,
                    user=assignee,
                    notification_type=TaskNotification.Type.DEADLINE_REMINDER,
                    created_at__date=now.date(),
                ).exists()
                if already:
                    continue

                TaskNotification.objects.create(
                    user=assignee,
                    task=task,
                    notification_type=TaskNotification.Type.DEADLINE_REMINDER,
                    message=f'Công việc "{task.title}" sắp đến hạn ({timezone.localtime(task.deadline):%d/%m %H:%M})',
                )
                if pref_allows(assignee, 'email_on_deadline'):
                    send_html_email(
                        f'[ITTMS] Nhắc hạn: {task.title}',
                        'deadline_reminder',
                        {'task': task, 'recipient': assignee},
                        assignee,
                    )
                sent += 1

        self.stdout.write(self.style.SUCCESS(f'Đã gửi {sent} nhắc nhở deadline.'))
