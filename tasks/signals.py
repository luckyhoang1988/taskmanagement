import json
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.template.loader import render_to_string
from django.utils import timezone

from .models import (
    NotificationPreference,
    Task,
    TaskActivity,
    TaskComment,
    TaskNotification,
    WebhookEndpoint,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def send_html_email(subject, template, context, recipient):
    """Gửi email HTML (kèm bản text) cho 1 người nhận, bỏ qua nếu không có email."""
    if not recipient or not recipient.email:
        return
    html_body = render_to_string(f'emails/{template}.html', context)
    text_body = render_to_string(f'emails/{template}.txt', context)
    msg = EmailMultiAlternatives(
        subject, text_body, settings.DEFAULT_FROM_EMAIL, [recipient.email]
    )
    msg.attach_alternative(html_body, 'text/html')
    msg.send(fail_silently=True)


def pref_allows(user, attr):
    """Kiểm tra tùy chọn thông báo của user (mặc định True nếu chưa cấu hình)."""
    return getattr(NotificationPreference.for_user(user), attr, True)


def dispatch_webhooks(event, text):
    """POST payload tương thích Slack ({"text": ...}) tới các webhook đang bật."""
    payload = json.dumps({'text': text}).encode('utf-8')
    for hook in WebhookEndpoint.objects.filter(is_active=True):
        if not hook.matches(event):
            continue
        try:
            req = urllib.request.Request(
                hook.url, data=payload, headers={'Content-Type': 'application/json'}
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            # Webhook lỗi không được làm hỏng luồng chính
            pass


def create_next_occurrence(task):
    """Sinh occurrence kế tiếp cho task lặp lại (idempotent qua cờ)."""
    if task.recurrence == Task.Recurrence.NONE or task.next_occurrence_created:
        return None
    delta = {
        Task.Recurrence.DAILY: timedelta(days=1),
        Task.Recurrence.WEEKLY: timedelta(weeks=1),
        Task.Recurrence.MONTHLY: timedelta(days=30),
    }.get(task.recurrence)
    if not delta:
        return None
    next_deadline = task.deadline + delta
    if task.recurrence_until and next_deadline.date() > task.recurrence_until:
        return None

    # Đánh dấu task hiện tại đã sinh occurrence (tránh trùng), không kích hoạt lại signal sâu
    Task.objects.filter(pk=task.pk).update(next_occurrence_created=True)

    return Task.objects.create(
        title=task.title,
        description=task.description,
        priority=task.priority,
        assigned_to=task.assigned_to,
        created_by=task.created_by,
        project=task.project,
        deadline=next_deadline,
        estimated_hours=task.estimated_hours,
        recurrence=task.recurrence,
        recurrence_until=task.recurrence_until,
    )


# ---------------------------------------------------------------------------
# Task: theo dõi thay đổi + thông báo
# ---------------------------------------------------------------------------
@receiver(pre_save, sender=Task)
def track_task_changes(sender, instance, **kwargs):
    """Ghi nhớ giá trị cũ và tự set mốc thời gian theo trạng thái."""
    if instance.pk:
        old = Task.objects.filter(pk=instance.pk).only('status', 'assigned_to').first()
        instance._old_status = old.status if old else None
        instance._old_assigned_to_id = old.assigned_to_id if old else None
    else:
        instance._old_status = None
        instance._old_assigned_to_id = None

    if instance.status == Task.Status.IN_PROGRESS and instance.started_at is None:
        instance.started_at = timezone.now()
    if instance.status == Task.Status.DONE:
        if instance.completed_at is None:
            instance.completed_at = timezone.now()
        instance.progress_percentage = 100
    elif instance.status != Task.Status.DONE:
        instance.completed_at = None


@receiver(post_save, sender=Task)
def on_task_saved(sender, instance, created, **kwargs):
    if created:
        TaskActivity.objects.create(
            task=instance, user=instance.created_by,
            action=TaskActivity.Action.CREATED,
            new_value=instance.title,
        )
        TaskNotification.objects.create(
            user=instance.assigned_to, task=instance,
            notification_type=TaskNotification.Type.ASSIGNED,
            message=f'Bạn được giao công việc: "{instance.title}"',
        )
        if pref_allows(instance.assigned_to, 'email_on_assigned'):
            send_html_email(
                f'[ITTMS] Bạn có công việc mới: {instance.title}',
                'task_assigned',
                {'task': instance, 'recipient': instance.assigned_to},
                instance.assigned_to,
            )
        dispatch_webhooks(
            WebhookEndpoint.Event.TASK_CREATED,
            f'📋 Công việc mới: *{instance.title}* → {instance.assigned_to.display_name()}',
        )
        return

    old_status = getattr(instance, '_old_status', None)
    old_assignee = getattr(instance, '_old_assigned_to_id', None)

    # Đổi người thực hiện
    if old_assignee is not None and old_assignee != instance.assigned_to_id:
        TaskActivity.objects.create(
            task=instance, user=instance.created_by,
            action=TaskActivity.Action.REASSIGNED,
            new_value=instance.assigned_to.display_name(),
        )
        TaskNotification.objects.create(
            user=instance.assigned_to, task=instance,
            notification_type=TaskNotification.Type.REASSIGNED,
            message=f'Bạn được chuyển giao công việc: "{instance.title}"',
        )
        if pref_allows(instance.assigned_to, 'email_on_assigned'):
            send_html_email(
                f'[ITTMS] Bạn được giao công việc: {instance.title}',
                'task_assigned',
                {'task': instance, 'recipient': instance.assigned_to},
                instance.assigned_to,
            )

    # Đổi trạng thái
    if old_status is not None and old_status != instance.status:
        TaskActivity.objects.create(
            task=instance, user=instance.assigned_to,
            action=TaskActivity.Action.STATUS_CHANGED,
            old_value=dict(Task.Status.choices).get(old_status, old_status),
            new_value=instance.get_status_display(),
        )
        TaskNotification.objects.create(
            user=instance.created_by, task=instance,
            notification_type=TaskNotification.Type.STATUS_CHANGED,
            message=(
                f'{instance.assigned_to.display_name()} đã đổi trạng thái '
                f'"{instance.title}" sang {instance.get_status_display()}'
            ),
        )
        if pref_allows(instance.created_by, 'email_on_status_change'):
            send_html_email(
                f'[ITTMS] Cập nhật trạng thái: {instance.title}',
                'status_changed',
                {'task': instance, 'recipient': instance.created_by},
                instance.created_by,
            )
        dispatch_webhooks(
            WebhookEndpoint.Event.STATUS_CHANGED,
            f'🔄 *{instance.title}* → {instance.get_status_display()} '
            f'({instance.assigned_to.display_name()})',
        )
        # Task lặp lại: khi hoàn thành thì sinh occurrence kế tiếp
        if instance.status == Task.Status.DONE:
            create_next_occurrence(instance)


# ---------------------------------------------------------------------------
# Comment: thông báo cho bên còn lại
# ---------------------------------------------------------------------------
@receiver(post_save, sender=TaskComment)
def on_comment_created(sender, instance, created, **kwargs):
    if not created:
        return
    task = instance.task
    TaskActivity.objects.create(
        task=task, user=instance.author,
        action=TaskActivity.Action.COMMENTED,
        new_value=instance.content[:120],
    )
    # Người nhận = bên còn lại (người giao <-> người thực hiện), trừ chính tác giả
    recipients = {task.created_by_id, task.assigned_to_id} - {instance.author_id}
    for uid in recipients:
        user = get_user_model().objects.filter(pk=uid).first()
        if not user:
            continue
        TaskNotification.objects.create(
            user=user, task=task,
            notification_type=TaskNotification.Type.COMMENT,
            message=f'{instance.author.display_name()} đã bình luận trên "{task.title}"',
        )
        if pref_allows(user, 'email_on_comment'):
            send_html_email(
                f'[ITTMS] Bình luận mới: {task.title}',
                'new_comment',
                {'task': task, 'comment': instance, 'recipient': user},
                user,
            )
