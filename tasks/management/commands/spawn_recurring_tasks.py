from django.core.management.base import BaseCommand

from tasks.models import Task
from tasks.signals import create_next_occurrence


class Command(BaseCommand):
    help = (
        'Sinh occurrence kế tiếp cho các task lặp lại đã hoàn thành nhưng '
        'chưa tạo occurrence (bổ sung cho signal, chạy định kỳ qua cron/Task Scheduler).'
    )

    def handle(self, *args, **options):
        pending = Task.objects.filter(
            status=Task.Status.DONE,
            next_occurrence_created=False,
        ).exclude(recurrence=Task.Recurrence.NONE)

        created = 0
        for task in pending:
            if create_next_occurrence(task):
                created += 1

        self.stdout.write(self.style.SUCCESS(f'Đã sinh {created} occurrence lặp lại.'))
