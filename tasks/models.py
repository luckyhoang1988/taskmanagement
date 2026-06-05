from django.conf import settings
from django.db import models
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone


class Project(models.Model):
    """Dự án nhóm các công việc liên quan."""

    name = models.CharField('Tên dự án', max_length=150)
    description = models.TextField('Mô tả', blank=True)
    color = models.CharField('Màu (hex)', max_length=7, default='#7B68EE')
    is_active = models.BooleanField('Đang hoạt động', default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_projects',
        verbose_name='Người tạo',
    )
    created_at = models.DateTimeField('Tạo lúc', auto_now_add=True)

    class Meta:
        verbose_name = 'Dự án'
        verbose_name_plural = 'Dự án'
        ordering = ['name']
        permissions = [
            ('manage_projects', 'Quản lý dự án'),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('tasks:project_detail', args=[self.pk])


class Task(models.Model):
    """Công việc được Manager tạo và giao cho một hoặc nhiều Employee."""

    class Priority(models.TextChoices):
        LOW = 'low', 'Thấp'
        MEDIUM = 'medium', 'Trung bình'
        HIGH = 'high', 'Cao'
        CRITICAL = 'critical', 'Khẩn cấp'

    class Status(models.TextChoices):
        NEW = 'new', 'Mới'
        IN_PROGRESS = 'in_progress', 'Đang làm'
        TESTING = 'testing', 'Đang kiểm thử'
        DONE = 'done', 'Hoàn thành'

    class Recurrence(models.TextChoices):
        NONE = 'none', 'Không lặp'
        DAILY = 'daily', 'Hàng ngày'
        WEEKLY = 'weekly', 'Hàng tuần'
        MONTHLY = 'monthly', 'Hàng tháng'

    title = models.CharField('Tiêu đề', max_length=255)
    description = models.TextField('Mô tả', blank=True)
    priority = models.CharField(
        'Độ ưu tiên', max_length=20, choices=Priority.choices, default=Priority.MEDIUM
    )
    status = models.CharField(
        'Trạng thái', max_length=20, choices=Status.choices, default=Status.NEW
    )
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='assigned_tasks',
        verbose_name='Người thực hiện',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_tasks',
        verbose_name='Người giao',
    )
    deadline = models.DateTimeField('Hạn chót')
    started_at = models.DateTimeField('Bắt đầu lúc', null=True, blank=True)
    completed_at = models.DateTimeField('Hoàn thành lúc', null=True, blank=True)
    progress_percentage = models.PositiveIntegerField('Tiến độ (%)', default=0)
    estimated_hours = models.DecimalField(
        'Giờ ước tính', max_digits=6, decimal_places=1, null=True, blank=True
    )
    actual_hours = models.DecimalField(
        'Giờ thực tế', max_digits=6, decimal_places=1, null=True, blank=True
    )
    created_at = models.DateTimeField('Tạo lúc', auto_now_add=True)
    updated_at = models.DateTimeField('Cập nhật lúc', auto_now=True)

    # --- Phase 3 ---
    project = models.ForeignKey(
        Project,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tasks',
        verbose_name='Dự án',
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subtasks',
        verbose_name='Công việc cha',
    )
    depends_on = models.ManyToManyField(
        'self',
        symmetrical=False,
        blank=True,
        related_name='dependents',
        verbose_name='Phụ thuộc vào',
    )
    recurrence = models.CharField(
        'Lặp lại', max_length=20, choices=Recurrence.choices, default=Recurrence.NONE
    )
    recurrence_until = models.DateField('Lặp đến ngày', null=True, blank=True)
    next_occurrence_created = models.BooleanField(default=False, editable=False)
    followers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='followed_tasks',
        blank=True,
        verbose_name='Người theo dõi',
    )

    class Meta:
        verbose_name = 'Công việc'
        verbose_name_plural = 'Công việc'
        ordering = ['-created_at']
        permissions = [
            ('manage_tasks', 'Quản lý công việc của mọi người'),
            ('manage_team', 'Xem thông tin nhóm'),
            ('view_reports', 'Xem & xuất báo cáo'),
        ]
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['deadline']),
            models.Index(fields=['created_at']),
            models.Index(fields=['project']),
            models.Index(fields=['parent']),
            # Hỗ trợ truy vấn quá hạn: deadline < now AND status != done
            models.Index(fields=['status', 'deadline']),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('tasks:task_detail', args=[self.pk])

    # --- Người thực hiện (nhiều người) ---
    def assignee_names(self):
        """Chuỗi tên các người được giao, ngăn cách bằng dấu phẩy."""
        return ', '.join(u.display_name() for u in self.assignees.all())

    def is_assignee(self, user):
        """User có nằm trong danh sách người thực hiện không."""
        return self.assignees.filter(pk=user.pk).exists()

    @property
    def is_overdue(self):
        """Quá hạn: còn deadline ở quá khứ và chưa hoàn thành."""
        return self.status != self.Status.DONE and self.deadline < timezone.now()

    @property
    def completed_on_time(self):
        """Hoàn thành đúng hạn (chỉ áp dụng cho task đã done)."""
        if self.status != self.Status.DONE or not self.completed_at:
            return None
        return self.completed_at <= self.deadline

    # --- Sub-task ---
    @property
    def subtask_progress(self):
        """Tỉ lệ % công việc con đã hoàn thành (None nếu không có con)."""
        agg = self.subtasks.aggregate(
            total=Count('id'),
            done=Count('id', filter=Q(status=self.Status.DONE)),
        )
        if not agg['total']:
            return None
        return round(agg['done'] / agg['total'] * 100)

    # --- Checklist ---
    @property
    def checklist_progress(self):
        """(số mục đã tick, tổng mục, %) của checklist; None nếu chưa có mục."""
        agg = self.checklist.aggregate(
            total=Count('id'),
            done=Count('id', filter=Q(is_done=True)),
        )
        if not agg['total']:
            return None
        return {
            'done': agg['done'],
            'total': agg['total'],
            'percent': round(agg['done'] / agg['total'] * 100),
        }

    # --- Dependencies ---
    def blocking_dependencies(self):
        """Các task phụ thuộc chưa hoàn thành (chặn việc đánh dấu hoàn thành)."""
        return self.depends_on.exclude(status=self.Status.DONE)

    @property
    def is_blocked(self):
        return self.depends_on.exclude(status=self.Status.DONE).exists()

    @property
    def priority_color(self):
        return {
            self.Priority.LOW: 'secondary',
            self.Priority.MEDIUM: 'info',
            self.Priority.HIGH: 'warning',
            self.Priority.CRITICAL: 'danger',
        }.get(self.priority, 'secondary')

    @property
    def status_color(self):
        return {
            self.Status.NEW: 'secondary',
            self.Status.IN_PROGRESS: 'primary',
            self.Status.TESTING: 'warning',
            self.Status.DONE: 'success',
        }.get(self.status, 'secondary')


class TaskNotification(models.Model):
    """Thông báo gửi tới user khi có sự kiện liên quan task."""

    class Type(models.TextChoices):
        ASSIGNED = 'assigned', 'Được giao việc'
        STATUS_CHANGED = 'status_changed', 'Cập nhật trạng thái'
        DEADLINE_REMINDER = 'deadline_reminder', 'Nhắc hạn chót'
        COMMENT = 'comment', 'Bình luận mới'
        REASSIGNED = 'reassigned', 'Chuyển người thực hiện'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Người nhận',
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Công việc',
    )
    notification_type = models.CharField(
        'Loại', max_length=30, choices=Type.choices
    )
    message = models.CharField('Nội dung', max_length=255, blank=True)
    is_read = models.BooleanField('Đã đọc', default=False)
    created_at = models.DateTimeField('Tạo lúc', auto_now_add=True)

    class Meta:
        verbose_name = 'Thông báo'
        verbose_name_plural = 'Thông báo'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read']),
        ]

    def __str__(self):
        return f'{self.get_notification_type_display()} - {self.task.title}'


class TaskComment(models.Model):
    """Bình luận trao đổi giữa Manager và Employee trên một task."""

    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='comments', verbose_name='Công việc'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Người viết',
    )
    content = models.TextField('Nội dung')
    created_at = models.DateTimeField('Tạo lúc', auto_now_add=True)

    class Meta:
        verbose_name = 'Bình luận'
        verbose_name_plural = 'Bình luận'
        ordering = ['created_at']
        indexes = [models.Index(fields=['task', 'created_at'])]

    def __str__(self):
        return f'{self.author.display_name()}: {self.content[:40]}'


class TaskActivity(models.Model):
    """Nhật ký hoạt động (audit trail) của task."""

    class Action(models.TextChoices):
        CREATED = 'created', 'Tạo công việc'
        STATUS_CHANGED = 'status_changed', 'Đổi trạng thái'
        REASSIGNED = 'reassigned', 'Đổi người thực hiện'
        PROGRESS_UPDATED = 'progress_updated', 'Cập nhật tiến độ'
        COMMENTED = 'commented', 'Bình luận'
        EDITED = 'edited', 'Chỉnh sửa'

    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='activities', verbose_name='Công việc'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='activities',
        verbose_name='Người thực hiện',
    )
    action = models.CharField('Hành động', max_length=30, choices=Action.choices)
    old_value = models.CharField('Giá trị cũ', max_length=255, blank=True)
    new_value = models.CharField('Giá trị mới', max_length=255, blank=True)
    timestamp = models.DateTimeField('Thời điểm', auto_now_add=True)

    class Meta:
        verbose_name = 'Hoạt động'
        verbose_name_plural = 'Nhật ký hoạt động'
        ordering = ['-timestamp']
        indexes = [models.Index(fields=['task', 'timestamp'])]

    def __str__(self):
        return f'{self.get_action_display()} - {self.task.title}'


class NotificationPreference(models.Model):
    """Tùy chọn nhận thông báo của từng user."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notification_preference',
        verbose_name='Người dùng',
    )
    email_on_assigned = models.BooleanField('Email khi được giao việc', default=True)
    email_on_status_change = models.BooleanField('Email khi đổi trạng thái', default=True)
    email_on_comment = models.BooleanField('Email khi có bình luận', default=True)
    email_on_deadline = models.BooleanField('Email nhắc hạn chót', default=True)

    class Meta:
        verbose_name = 'Tùy chọn thông báo'
        verbose_name_plural = 'Tùy chọn thông báo'

    def __str__(self):
        return f'Tùy chọn thông báo của {self.user.display_name()}'

    @classmethod
    def for_user(cls, user):
        """Lấy (hoặc tạo mặc định) tùy chọn cho user."""
        pref, _ = cls.objects.get_or_create(user=user)
        return pref


def attachment_upload_path(instance, filename):
    return f'task_attachments/{instance.task_id}/{filename}'


class TaskAttachment(models.Model):
    """File đính kèm trên task."""

    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='attachments', verbose_name='Công việc'
    )
    file = models.FileField('Tệp', upload_to=attachment_upload_path)
    original_name = models.CharField('Tên gốc', max_length=255, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploaded_attachments',
        verbose_name='Người tải lên',
    )
    uploaded_at = models.DateTimeField('Tải lên lúc', auto_now_add=True)

    class Meta:
        verbose_name = 'Tệp đính kèm'
        verbose_name_plural = 'Tệp đính kèm'
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.original_name or self.file.name


class WebhookEndpoint(models.Model):
    """Điểm nhận webhook ngoài (tương thích Slack incoming webhook).

    Khi có sự kiện task (tạo / đổi trạng thái), hệ thống POST JSON tới url.
    """

    class Event(models.TextChoices):
        TASK_CREATED = 'task_created', 'Tạo công việc'
        STATUS_CHANGED = 'status_changed', 'Đổi trạng thái'
        ALL = 'all', 'Tất cả sự kiện'

    name = models.CharField('Tên', max_length=100)
    url = models.URLField('URL')
    event = models.CharField('Sự kiện', max_length=20, choices=Event.choices, default=Event.ALL)
    is_active = models.BooleanField('Đang bật', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Webhook'
        verbose_name_plural = 'Webhook'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} → {self.url}'

    def matches(self, event):
        return self.is_active and self.event in (event, self.Event.ALL)


class ChecklistItem(models.Model):
    """Một mục việc nhỏ (tick hoàn thành) bên trong một task."""

    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='checklist', verbose_name='Công việc'
    )
    text = models.CharField('Nội dung', max_length=255)
    is_done = models.BooleanField('Đã xong', default=False)
    order = models.PositiveIntegerField('Thứ tự', default=0)
    created_at = models.DateTimeField('Tạo lúc', auto_now_add=True)

    class Meta:
        verbose_name = 'Mục checklist'
        verbose_name_plural = 'Checklist'
        ordering = ['order', 'id']

    def __str__(self):
        return self.text


def clone_task(task, created_by, **overrides):
    """Tạo bản sao của ``task`` (kèm assignees + checklist), trạng thái về Mới.

    Không sao chép depends_on / recurrence / subtask. ``overrides`` cho phép
    ghi đè field (vd deadline) khi dùng cho task lặp lại.
    """
    fields = {
        'title': f'{task.title} (bản sao)',
        'description': task.description,
        'priority': task.priority,
        'created_by': created_by,
        'project': task.project,
        'deadline': task.deadline,
        'estimated_hours': task.estimated_hours,
        'status': Task.Status.NEW,
    }
    fields.update(overrides)
    new_task = Task.objects.create(**fields)
    # Sao chép người thực hiện (kích hoạt m2m_changed → thông báo cho từng người)
    new_task.assignees.set(task.assignees.all())
    # Sao chép checklist (tick về chưa xong)
    items = [
        ChecklistItem(task=new_task, text=it.text, order=it.order)
        for it in task.checklist.all()
    ]
    if items:
        ChecklistItem.objects.bulk_create(items)
    return new_task
