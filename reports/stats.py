"""Tính toán số liệu báo cáo, dùng chung cho view HTML và export Excel/PDF."""
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, F, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from tasks.models import Task

User = get_user_model()


def overall_summary():
    """Số liệu tổng quan toàn hệ thống."""
    tasks = Task.objects.all()
    total = tasks.count()
    done = tasks.filter(status=Task.Status.DONE)
    done_count = done.count()
    overdue = tasks.filter(deadline__lt=timezone.now()).exclude(status=Task.Status.DONE).count()
    # Đúng hạn: completed_at <= deadline
    on_time = done.filter(completed_at__lte=F('deadline')).count()

    return {
        'total': total,
        'done': done_count,
        'overdue': overdue,
        'completion_rate': round(done_count / total * 100, 1) if total else 0.0,
        'on_time_rate': round(on_time / done_count * 100, 1) if done_count else 0.0,
    }


def productivity_by_employee():
    """Năng suất theo từng nhân viên (chỉ tính user có task được giao)."""
    rows = (
        User.objects.annotate(
            total=Count('assigned_tasks'),
            done=Count('assigned_tasks', filter=Q(assigned_tasks__status=Task.Status.DONE)),
            overdue=Count(
                'assigned_tasks',
                filter=Q(assigned_tasks__deadline__lt=timezone.now())
                & ~Q(assigned_tasks__status=Task.Status.DONE),
            ),
            on_time=Count(
                'assigned_tasks',
                filter=Q(assigned_tasks__status=Task.Status.DONE)
                & Q(assigned_tasks__completed_at__lte=F('assigned_tasks__deadline')),
            ),
            avg_hours=Avg('assigned_tasks__actual_hours'),
        )
        .filter(total__gt=0)
        .order_by('-done')
    )
    result = []
    for u in rows:
        result.append({
            'name': u.display_name(),
            'total': u.total,
            'done': u.done,
            'overdue': u.overdue,
            'completion_rate': round(u.done / u.total * 100, 1) if u.total else 0.0,
            'on_time_rate': round(u.on_time / u.done * 100, 1) if u.done else 0.0,
            'avg_hours': round(float(u.avg_hours), 1) if u.avg_hours is not None else None,
        })
    return result


def status_distribution():
    """Phân bố task theo trạng thái (cho biểu đồ tròn)."""
    counts = {row['status']: row['n'] for row in Task.objects.values('status').annotate(n=Count('id'))}
    return [
        {'label': label, 'value': counts.get(value, 0)}
        for value, label in Task.Status.choices
    ]


def completion_trend(days=14):
    """Số task hoàn thành theo ngày trong N ngày gần nhất (cho biểu đồ đường)."""
    since = timezone.now() - timezone.timedelta(days=days)
    rows = (
        Task.objects.filter(status=Task.Status.DONE, completed_at__gte=since)
        .annotate(day=TruncDate('completed_at'))
        .values('day')
        .annotate(n=Count('id'))
        .order_by('day')
    )
    return [{'day': r['day'].strftime('%d/%m'), 'value': r['n']} for r in rows]
