import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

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

User = get_user_model()


class BaseSetup(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username='boss', password='pass12345', role=User.Role.MANAGER,
            email='boss@x.com', first_name='Sếp',
        )
        self.emp1 = User.objects.create_user(
            username='emp1', password='pass12345', role=User.Role.EMPLOYEE,
            email='emp1@x.com', first_name='NV1',
        )
        self.emp2 = User.objects.create_user(
            username='emp2', password='pass12345', role=User.Role.EMPLOYEE,
            email='emp2@x.com', first_name='NV2',
        )

    def make_task(self, **kwargs):
        defaults = dict(
            title='Task A',
            assigned_to=self.emp1,
            created_by=self.manager,
            deadline=timezone.now() + timedelta(days=2),
        )
        defaults.update(kwargs)
        return Task.objects.create(**defaults)


class ModelTests(BaseSetup):
    def test_is_overdue(self):
        past = self.make_task(deadline=timezone.now() - timedelta(days=1))
        self.assertTrue(past.is_overdue)
        future = self.make_task(deadline=timezone.now() + timedelta(days=1))
        self.assertFalse(future.is_overdue)

    def test_done_not_overdue(self):
        t = self.make_task(deadline=timezone.now() - timedelta(days=1), status=Task.Status.DONE)
        self.assertFalse(t.is_overdue)

    def test_done_sets_completed_and_progress(self):
        t = self.make_task()
        t.status = Task.Status.DONE
        t.save()
        t.refresh_from_db()
        self.assertIsNotNone(t.completed_at)
        self.assertEqual(t.progress_percentage, 100)

    def test_in_progress_sets_started_at(self):
        t = self.make_task()
        t.status = Task.Status.IN_PROGRESS
        t.save()
        t.refresh_from_db()
        self.assertIsNotNone(t.started_at)

    def test_is_manager_property(self):
        self.assertTrue(self.manager.is_manager)
        self.assertFalse(self.emp1.is_manager)


class SignalTests(BaseSetup):
    def test_assignment_creates_notification_and_email(self):
        mail.outbox = []
        t = self.make_task()
        notif = TaskNotification.objects.filter(
            user=self.emp1, task=t, notification_type=TaskNotification.Type.ASSIGNED
        )
        self.assertEqual(notif.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_status_change_notifies_creator(self):
        t = self.make_task()
        t.status = Task.Status.IN_PROGRESS
        t.save()
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.manager, task=t,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
            ).exists()
        )


class PermissionTests(BaseSetup):
    def test_employee_cannot_view_others_task(self):
        t = self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:task_detail', args=[t.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_employee_can_view_own_task(self):
        t = self.make_task(assigned_to=self.emp1)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:task_detail', args=[t.pk]))
        self.assertEqual(resp.status_code, 200)

    def test_employee_cannot_create_task(self):
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:task_create'))
        self.assertEqual(resp.status_code, 403)

    def test_manager_can_create_task(self):
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:task_create'))
        self.assertEqual(resp.status_code, 200)

    def test_employee_cannot_update_others_status(self):
        t = self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(
            reverse('tasks:task_detail', args=[t.pk]),
            {'status': Task.Status.DONE, 'progress_percentage': 100},
        )
        self.assertEqual(resp.status_code, 403)

    def test_assigned_employee_can_update_status(self):
        t = self.make_task(assigned_to=self.emp1)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(
            reverse('tasks:task_detail', args=[t.pk]),
            {'status': Task.Status.IN_PROGRESS, 'progress_percentage': 50},
        )
        self.assertEqual(resp.status_code, 302)
        t.refresh_from_db()
        self.assertEqual(t.status, Task.Status.IN_PROGRESS)
        self.assertEqual(t.progress_percentage, 50)


class DashboardTests(BaseSetup):
    def test_employee_dashboard_only_own_tasks(self):
        self.make_task(assigned_to=self.emp1)
        self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['stats']['total'], 1)

    def test_manager_dashboard_counts_all(self):
        self.make_task(assigned_to=self.emp1)
        self.make_task(assigned_to=self.emp2)
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:dashboard'))
        self.assertEqual(resp.context['stats']['total'], 2)


class CommentTests(BaseSetup):
    def test_comment_creates_activity_and_notifies_other_party(self):
        task = self.make_task(assigned_to=self.emp1)  # created_by=manager
        self.client.login(username='emp1', password='pass12345')
        mail.outbox = []
        resp = self.client.post(
            reverse('tasks:add_comment', args=[task.pk]), {'content': 'Xin chào sếp'}
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(TaskComment.objects.filter(task=task).count(), 1)
        # Activity COMMENTED được ghi
        self.assertTrue(
            TaskActivity.objects.filter(task=task, action=TaskActivity.Action.COMMENTED).exists()
        )
        # Manager (bên còn lại) nhận thông báo + email
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.manager, task=task,
                notification_type=TaskNotification.Type.COMMENT,
            ).exists()
        )
        self.assertEqual(len(mail.outbox), 1)

    def test_outsider_cannot_comment(self):
        task = self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(
            reverse('tasks:add_comment', args=[task.pk]), {'content': 'hi'}
        )
        self.assertEqual(resp.status_code, 403)


class ActivityLogTests(BaseSetup):
    def test_creation_logs_activity(self):
        task = self.make_task()
        self.assertTrue(
            TaskActivity.objects.filter(task=task, action=TaskActivity.Action.CREATED).exists()
        )

    def test_reassign_notifies_new_assignee_and_logs(self):
        task = self.make_task(assigned_to=self.emp1)
        task.assigned_to = self.emp2
        task.save()
        self.assertTrue(
            TaskActivity.objects.filter(task=task, action=TaskActivity.Action.REASSIGNED).exists()
        )
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.emp2, task=task,
                notification_type=TaskNotification.Type.REASSIGNED,
            ).exists()
        )


class NotificationPreferenceTests(BaseSetup):
    def test_preference_suppresses_email(self):
        pref = NotificationPreference.for_user(self.emp1)
        pref.email_on_assigned = False
        pref.save()
        mail.outbox = []
        self.make_task(assigned_to=self.emp1)
        # Vẫn tạo notification in-app nhưng không gửi email
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.emp1, notification_type=TaskNotification.Type.ASSIGNED
            ).exists()
        )


class BulkActionTests(BaseSetup):
    def test_bulk_set_status(self):
        t1 = self.make_task(assigned_to=self.emp1)
        t2 = self.make_task(assigned_to=self.emp2)
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_bulk_action'), {
            'task_ids': [t1.pk, t2.pk],
            'bulk_action': 'set_status',
            'new_status': Task.Status.DONE,
        })
        self.assertEqual(resp.status_code, 302)
        t1.refresh_from_db(); t2.refresh_from_db()
        self.assertEqual(t1.status, Task.Status.DONE)
        self.assertEqual(t2.status, Task.Status.DONE)

    def test_bulk_delete(self):
        t1 = self.make_task(assigned_to=self.emp1)
        self.client.login(username='boss', password='pass12345')
        self.client.post(reverse('tasks:task_bulk_action'), {
            'task_ids': [t1.pk], 'bulk_action': 'delete',
        })
        self.assertFalse(Task.objects.filter(pk=t1.pk).exists())

    def test_employee_cannot_bulk(self):
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:task_bulk_action'), {
            'task_ids': [1], 'bulk_action': 'delete',
        })
        self.assertEqual(resp.status_code, 403)


class CsvImportTests(BaseSetup):
    def test_import_creates_tasks(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        csv_content = (
            'title,description,assigned_to,priority,deadline,estimated_hours\n'
            'Việc nhập 1,Mô tả,emp1,high,2026-07-01 09:00,4\n'
            'Việc nhập 2,,emp2,low,2026-07-02 10:00,\n'
        ).encode('utf-8')
        upload = SimpleUploadedFile('tasks.csv', csv_content, content_type='text/csv')
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_import'), {'csv_file': upload})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Task.objects.filter(title='Việc nhập 1').exists())
        self.assertTrue(Task.objects.filter(title='Việc nhập 2').exists())


# ===========================================================================
# PHASE 3
# ===========================================================================
class ProjectTests(BaseSetup):
    def test_manager_creates_project(self):
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:project_create'), {
            'name': 'Dự án A', 'description': 'mô tả', 'color': '#7B68EE', 'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Project.objects.filter(name='Dự án A').exists())

    def test_employee_cannot_access_projects(self):
        self.client.login(username='emp1', password='pass12345')
        self.assertEqual(self.client.get(reverse('tasks:project_list')).status_code, 403)

    def test_filter_tasks_by_project(self):
        proj = Project.objects.create(name='P1', created_by=self.manager)
        t = self.make_task(assigned_to=self.emp1)
        t.project = proj
        t.save()
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:task_list'), {'project': proj.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context['tasks']), [t])


class SubtaskTests(BaseSetup):
    def test_add_subtask(self):
        parent = self.make_task(assigned_to=self.emp1)
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:add_subtask', args=[parent.pk]), {
            'title': 'Con 1', 'assigned_to': self.emp1.pk,
            'deadline': '2026-07-01T09:00',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(parent.subtasks.count(), 1)

    def test_subtask_progress(self):
        parent = self.make_task(assigned_to=self.emp1)
        s1 = self.make_task(assigned_to=self.emp1); s1.parent = parent; s1.save()
        s2 = self.make_task(assigned_to=self.emp1); s2.parent = parent; s2.save()
        s1.status = Task.Status.DONE; s1.save()
        self.assertEqual(parent.subtask_progress, 50)


class DependencyTests(BaseSetup):
    def test_blocked_task_cannot_be_completed_via_form(self):
        dep = self.make_task(assigned_to=self.emp1)  # chưa done
        task = self.make_task(assigned_to=self.emp1)
        task.depends_on.add(dep)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:task_detail', args=[task.pk]), {
            'status': Task.Status.DONE, 'progress_percentage': 100,
        })
        self.assertEqual(resp.status_code, 200)  # form lỗi, render lại
        task.refresh_from_db()
        self.assertNotEqual(task.status, Task.Status.DONE)

    def test_kanban_blocked_returns_400(self):
        dep = self.make_task(assigned_to=self.emp1)
        task = self.make_task(assigned_to=self.emp1)
        task.depends_on.add(dep)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.DONE,
        })
        self.assertEqual(resp.status_code, 400)


class KanbanTests(BaseSetup):
    def test_kanban_page(self):
        self.make_task(assigned_to=self.emp1)
        self.client.login(username='boss', password='pass12345')
        self.assertEqual(self.client.get(reverse('tasks:kanban')).status_code, 200)

    def test_kanban_update_status_ok(self):
        task = self.make_task(assigned_to=self.emp1)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.IN_PROGRESS,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()['ok'])
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)

    def test_kanban_update_others_task_forbidden(self):
        task = self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.DONE,
        })
        self.assertEqual(resp.status_code, 403)


class CalendarTests(BaseSetup):
    def test_calendar_page_and_feed(self):
        self.make_task(assigned_to=self.emp1)
        self.client.login(username='emp1', password='pass12345')
        self.assertEqual(self.client.get(reverse('tasks:calendar')).status_code, 200)
        feed = self.client.get(reverse('tasks:calendar_feed'))
        self.assertEqual(feed.status_code, 200)
        data = feed.json()
        self.assertEqual(len(data), 1)
        self.assertIn('start', data[0])


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class AttachmentTests(BaseSetup):
    def test_upload_and_delete_attachment(self):
        task = self.make_task(assigned_to=self.emp1)
        self.client.login(username='emp1', password='pass12345')
        upload = SimpleUploadedFile('note.txt', b'noi dung', content_type='text/plain')
        resp = self.client.post(reverse('tasks:attachment_upload', args=[task.pk]), {'file': upload})
        self.assertEqual(resp.status_code, 302)
        att = TaskAttachment.objects.get(task=task)
        self.assertEqual(att.original_name, 'note.txt')
        # Xóa
        resp = self.client.post(reverse('tasks:attachment_delete', args=[att.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(TaskAttachment.objects.filter(pk=att.pk).exists())

    def test_outsider_cannot_upload(self):
        task = self.make_task(assigned_to=self.emp2)
        self.client.login(username='emp1', password='pass12345')
        upload = SimpleUploadedFile('x.txt', b'x', content_type='text/plain')
        resp = self.client.post(reverse('tasks:attachment_upload', args=[task.pk]), {'file': upload})
        self.assertEqual(resp.status_code, 403)


class RecurringTests(BaseSetup):
    def test_completing_recurring_creates_next_occurrence(self):
        task = self.make_task(
            assigned_to=self.emp1,
            recurrence=Task.Recurrence.WEEKLY,
        )
        old_deadline = task.deadline
        count_before = Task.objects.count()
        task.status = Task.Status.DONE
        task.save()
        self.assertEqual(Task.objects.count(), count_before + 1)
        nxt = Task.objects.exclude(pk=task.pk).filter(recurrence=Task.Recurrence.WEEKLY).latest('created_at')
        self.assertEqual(nxt.deadline, old_deadline + timedelta(weeks=1))
        self.assertEqual(nxt.status, Task.Status.NEW)

    def test_no_duplicate_occurrence(self):
        task = self.make_task(assigned_to=self.emp1, recurrence=Task.Recurrence.DAILY)
        task.status = Task.Status.DONE
        task.save()
        count = Task.objects.count()
        # Lưu lại lần nữa không tạo thêm
        task.progress_percentage = 100
        task.save()
        self.assertEqual(Task.objects.count(), count)


class WebhookTests(BaseSetup):
    def test_matches_logic(self):
        hook = WebhookEndpoint(url='http://x', event=WebhookEndpoint.Event.STATUS_CHANGED, is_active=True)
        self.assertTrue(hook.matches(WebhookEndpoint.Event.STATUS_CHANGED))
        self.assertFalse(hook.matches(WebhookEndpoint.Event.TASK_CREATED))
        hook.event = WebhookEndpoint.Event.ALL
        self.assertTrue(hook.matches(WebhookEndpoint.Event.TASK_CREATED))
        hook.is_active = False
        self.assertFalse(hook.matches(WebhookEndpoint.Event.TASK_CREATED))

    def test_task_creation_with_active_webhook_does_not_crash(self):
        # URL không kết nối được -> dispatch phải nuốt lỗi, không làm hỏng tạo task
        WebhookEndpoint.objects.create(
            name='test', url='http://127.0.0.1:9/none', event=WebhookEndpoint.Event.ALL
        )
        task = self.make_task(assigned_to=self.emp1)
        self.assertTrue(Task.objects.filter(pk=task.pk).exists())
