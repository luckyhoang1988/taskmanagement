import calendar
import json
import logging
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db.models.signals import m2m_changed, post_save, pre_save
from django.dispatch import receiver
from django.template.loader import render_to_string
from django.utils import timezone

from .async_utils import run_async
from .models import (
    Task,
    TaskActivity,
    TaskComment,
    TaskNotification,
    WebhookEndpoint,
    clone_task,
)

logger = logging.getLogger('tasks.webhook')


# ---------------------------------------------------------------------------
# Hợp đồng view ↔ signal
# ---------------------------------------------------------------------------
# Các signal dưới đây đọc 2 thuộc tính tạm gắn lên instance Task trước khi save:
#   - ``_actor``: user thực hiện thao tác (để ghi đúng người đổi trạng thái);
#                 mặc định là ``created_by`` nếu view không gán.
#   - ``_is_new``: đánh dấu việc vừa được tạo, để m2m_changed bỏ qua log REASSIGNED.
# View nên dùng 2 helper này thay vì gán thuộc tính trực tiếp.
def set_actor(task, user):
    """Ghi nhận người thực hiện thao tác cho signal đọc khi save."""
    task._actor = user
    return task


def mark_new(task):
    """Đánh dấu task vừa tạo để m2m_changed không log REASSIGNED."""
    task._is_new = True
    return task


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
    """Kiểm tra tùy chọn thông báo của user (mặc định True nếu chưa cấu hình).

    Đọc relation ``notification_preference`` đã được ``select_related`` sẵn (nếu có)
    để tránh query get_or_create cho từng người nhận trong vòng lặp. Không tạo bản ghi
    ở đây — trang cấu hình dùng ``NotificationPreference.for_user`` khi cần tạo.
    """
    pref = getattr(user, 'notification_preference', None)
    return getattr(pref, attr, True)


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
        except Exception as exc:
            # Webhook lỗi không được làm hỏng luồng chính, nhưng phải ghi log để ops biết.
            logger.warning('Gửi webhook "%s" (%s) thất bại: %s', hook.name, hook.url, exc)


def add_one_month(dt):
    """Cộng đúng 1 tháng lịch vào ``dt``; kẹp ngày nếu tháng đích ít ngày hơn."""
    month = dt.month + 1
    year = dt.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def create_next_occurrence(task):
    """Sinh occurrence kế tiếp cho task lặp lại (idempotent, an toàn khi gọi đồng thời)."""
    if task.recurrence == Task.Recurrence.NONE or task.next_occurrence_created:
        return None
    if task.recurrence == Task.Recurrence.DAILY:
        next_deadline = task.deadline + timedelta(days=1)
    elif task.recurrence == Task.Recurrence.WEEKLY:
        next_deadline = task.deadline + timedelta(weeks=1)
    elif task.recurrence == Task.Recurrence.MONTHLY:
        next_deadline = add_one_month(task.deadline)
    else:
        return None
    if task.recurrence_until and next_deadline.date() > task.recurrence_until:
        return None

    # Giành quyền sinh occurrence bằng update có điều kiện nguyên tử: chỉ request nào
    # đổi được cờ False→True mới clone, tránh nhân đôi khi hai request DONE đồng thời.
    claimed = Task.objects.filter(
        pk=task.pk, next_occurrence_created=False
    ).update(next_occurrence_created=True)
    if not claimed:
        return None

    # Tái dùng clone_task (sao chép assignees + checklist); giữ nguyên tiêu đề gốc.
    return clone_task(
        task,
        task.created_by,
        title=task.title,
        deadline=next_deadline,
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
        old = Task.objects.filter(pk=instance.pk).only('status').first()
        instance._old_status = old.status if old else None
    else:
        instance._old_status = None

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
        # Thông báo "được giao" cho từng người đi qua m2m_changed (assignees chưa có ở đây).
        TaskActivity.objects.create(
            task=instance, user=instance.created_by,
            action=TaskActivity.Action.CREATED,
            new_value=instance.title,
        )
        run_async(
            dispatch_webhooks,
            WebhookEndpoint.Event.TASK_CREATED,
            f'📋 Công việc mới: *{instance.title}*',
        )
        return

    old_status = getattr(instance, '_old_status', None)
    # Người thực hiện thao tác (view gán _actor); mặc định là người giao.
    actor = getattr(instance, '_actor', None) or instance.created_by

    # Đổi trạng thái
    if old_status is not None and old_status != instance.status:
        TaskActivity.objects.create(
            task=instance, user=actor,
            action=TaskActivity.Action.STATUS_CHANGED,
            old_value=dict(Task.Status.choices).get(old_status, old_status),
            new_value=instance.get_status_display(),
        )
        # Người nhận = người giao + mọi người thực hiện + người theo dõi, trừ người thao tác.
        recipient_ids = (
            {instance.created_by_id}
            | set(instance.assignees.values_list('pk', flat=True))
            | set(instance.followers.values_list('pk', flat=True))
        ) - {actor.pk}
        message = (
            f'{actor.display_name()} đã đổi trạng thái '
            f'"{instance.title}" sang {instance.get_status_display()}'
        )
        recipients = (
            get_user_model().objects
            .filter(pk__in=recipient_ids)
            .select_related('notification_preference')
        )
        for user in recipients:
            TaskNotification.objects.create(
                user=user, task=instance,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
                message=message,
            )
            if pref_allows(user, 'email_on_status_change'):
                run_async(
                    send_html_email,
                    f'[ITTMS] Cập nhật trạng thái: {instance.title}',
                    'status_changed',
                    {'task': instance, 'recipient': user, 'actor': actor},
                    user,
                )
        run_async(
            dispatch_webhooks,
            WebhookEndpoint.Event.STATUS_CHANGED,
            f'🔄 *{instance.title}* → {instance.get_status_display()} '
            f'({actor.display_name()})',
        )
        # Task lặp lại: khi hoàn thành thì sinh occurrence kế tiếp
        if instance.status == Task.Status.DONE:
            create_next_occurrence(instance)


@receiver(m2m_changed, sender=Task.assignees.through)
def on_assignees_changed(sender, instance, action, pk_set, reverse, **kwargs):
    """Khi thêm người thực hiện: thông báo + email cho từng người mới.

    Bao trùm cả lúc tạo việc (form.save_m2m), sửa việc (thêm người) và gán lại
    hàng loạt. Lúc tạo mới (_is_new) bỏ qua log REASSIGNED vì đã có log "Tạo".
    """
    if action != 'post_add' or reverse or not pk_set:
        return
    is_new = getattr(instance, '_is_new', False)
    added = list(
        get_user_model().objects
        .filter(pk__in=pk_set)
        .select_related('notification_preference')
    )
    if not is_new and added:
        TaskActivity.objects.create(
            task=instance, user=instance.created_by,
            action=TaskActivity.Action.REASSIGNED,
            new_value=', '.join(u.display_name() for u in added),
        )
    for user in added:
        TaskNotification.objects.create(
            user=user, task=instance,
            notification_type=TaskNotification.Type.ASSIGNED,
            message=f'Bạn được giao công việc: "{instance.title}"',
        )
        if pref_allows(user, 'email_on_assigned'):
            run_async(
                send_html_email,
                f'[ITTMS] Bạn có công việc mới: {instance.title}',
                'task_assigned',
                {'task': instance, 'recipient': user},
                user,
            )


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
    # Người nhận = người giao + tất cả người thực hiện + người theo dõi, trừ tác giả
    recipient_ids = (
        {task.created_by_id}
        | set(task.assignees.values_list('pk', flat=True))
        | set(task.followers.values_list('pk', flat=True))
    ) - {instance.author_id}
    message = f'{instance.author.display_name()} đã bình luận trên "{task.title}"'
    recipients = (
        get_user_model().objects
        .filter(pk__in=recipient_ids)
        .select_related('notification_preference')
    )
    for user in recipients:
        TaskNotification.objects.create(
            user=user, task=task,
            notification_type=TaskNotification.Type.COMMENT,
            message=message,
        )
        if pref_allows(user, 'email_on_comment'):
            run_async(
                send_html_email,
                f'[ITTMS] Bình luận mới: {task.title}',
                'new_comment',
                {'task': task, 'comment': instance, 'recipient': user},
                user,
            )
