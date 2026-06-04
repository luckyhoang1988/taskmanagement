from django.contrib import admin

from .models import (
    NotificationPreference,
    Project,
    Task,
    TaskActivity,
    TaskAttachment,
    TaskComment,
    TaskNotification,
    WebhookEndpoint,
)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_by', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')


@admin.register(TaskAttachment)
class TaskAttachmentAdmin(admin.ModelAdmin):
    list_display = ('original_name', 'task', 'uploaded_by', 'uploaded_at')
    search_fields = ('original_name',)


@admin.register(WebhookEndpoint)
class WebhookEndpointAdmin(admin.ModelAdmin):
    list_display = ('name', 'url', 'event', 'is_active')
    list_filter = ('event', 'is_active')


class TaskCommentInline(admin.TabularInline):
    model = TaskComment
    extra = 0
    readonly_fields = ('author', 'content', 'created_at')


class TaskActivityInline(admin.TabularInline):
    model = TaskActivity
    extra = 0
    readonly_fields = ('user', 'action', 'old_value', 'new_value', 'timestamp')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'assigned_to', 'priority', 'status', 'recurrence', 'deadline')
    list_filter = ('status', 'priority', 'project', 'recurrence', 'assigned_to')
    search_fields = ('title', 'description')
    date_hierarchy = 'deadline'
    autocomplete_fields = ('assigned_to', 'created_by', 'parent')
    filter_horizontal = ('depends_on',)
    inlines = (TaskCommentInline, TaskActivityInline)


@admin.register(TaskNotification)
class TaskNotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'task', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('message',)


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ('task', 'author', 'created_at')
    search_fields = ('content',)


@admin.register(TaskActivity)
class TaskActivityAdmin(admin.ModelAdmin):
    list_display = ('task', 'user', 'action', 'timestamp')
    list_filter = ('action',)


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_on_assigned', 'email_on_status_change', 'email_on_comment', 'email_on_deadline')
