import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    ChecklistItem,
    NotificationPreference,
    Project,
    Task,
    TaskActivity,
    TaskAttachment,
    TaskComment,
    TaskNotification,
    WebhookEndpoint,
    clone_task,
)
from .forms import TaskForm
from .signals import add_one_month, create_next_occurrence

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
        # assignees là M2M → tạo task xong mới set; mặc định giao cho emp1
        assignees = kwargs.pop('assignees', [self.emp1])
        defaults = dict(
            title='Task A',
            created_by=self.manager,
            deadline=timezone.now() + timedelta(days=2),
        )
        defaults.update(kwargs)
        task = Task.objects.create(**defaults)
        task.assignees.set(assignees)
        return task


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
        # Người thực hiện (emp1) đổi trạng thái → người giao (manager) được báo.
        t = self.make_task()
        t.status = Task.Status.IN_PROGRESS
        t._actor = self.emp1
        t.save()
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.manager, task=t,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
            ).exists()
        )

    def test_status_change_does_not_notify_actor(self):
        # Người tự đổi trạng thái không nhận thông báo cho chính mình.
        t = self.make_task()
        t.status = Task.Status.IN_PROGRESS
        t._actor = self.emp1
        t.save()
        self.assertFalse(
            TaskNotification.objects.filter(
                user=self.emp1, task=t,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
            ).exists()
        )


class NotificationCountTests(BaseSetup):
    """Endpoint JSON trả số thông báo chưa đọc (badge navbar polling 20s)."""

    def test_count_reflects_unread(self):
        self.make_task()  # tạo 1 thông báo "được giao" cho emp1
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:notification_count'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['count'], 1)

    def test_count_zero_after_read_all(self):
        self.make_task()
        self.emp1.notifications.update(is_read=True)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:notification_count'))
        self.assertEqual(resp.json()['count'], 0)

    def test_count_requires_login(self):
        resp = self.client.get(reverse('tasks:notification_count'))
        self.assertEqual(resp.status_code, 302)  # redirect tới trang đăng nhập


class PermissionTests(BaseSetup):
    def test_employee_cannot_view_others_task(self):
        t = self.make_task(assignees=[self.emp2])
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:task_detail', args=[t.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_employee_can_view_own_task(self):
        t = self.make_task(assignees=[self.emp1])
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
        t = self.make_task(assignees=[self.emp2])
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(
            reverse('tasks:task_detail', args=[t.pk]),
            {'status': Task.Status.DONE, 'progress_percentage': 100},
        )
        self.assertEqual(resp.status_code, 403)

    def test_assigned_employee_can_update_status(self):
        t = self.make_task(assignees=[self.emp1])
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
        self.make_task(assignees=[self.emp1])
        self.make_task(assignees=[self.emp2])
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('tasks:dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['stats']['total'], 1)

    def test_manager_dashboard_counts_all(self):
        self.make_task(assignees=[self.emp1])
        self.make_task(assignees=[self.emp2])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:dashboard'))
        self.assertEqual(resp.context['stats']['total'], 2)


class CommentTests(BaseSetup):
    def test_comment_creates_activity_and_notifies_other_party(self):
        task = self.make_task(assignees=[self.emp1])  # created_by=manager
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
        task = self.make_task(assignees=[self.emp2])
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
        task = self.make_task(assignees=[self.emp1])
        # Thêm người thực hiện sau khi tạo → m2m_changed log REASSIGNED + báo người mới
        task.assignees.add(self.emp2)
        self.assertTrue(
            TaskActivity.objects.filter(task=task, action=TaskActivity.Action.REASSIGNED).exists()
        )
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.emp2, task=task,
                notification_type=TaskNotification.Type.ASSIGNED,
            ).exists()
        )


class NotificationPreferenceTests(BaseSetup):
    def test_preference_suppresses_email(self):
        pref = NotificationPreference.for_user(self.emp1)
        pref.email_on_assigned = False
        pref.save()
        mail.outbox = []
        self.make_task(assignees=[self.emp1])
        # Vẫn tạo notification in-app nhưng không gửi email
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.emp1, notification_type=TaskNotification.Type.ASSIGNED
            ).exists()
        )


class BulkActionTests(BaseSetup):
    def test_bulk_set_status(self):
        t1 = self.make_task(assignees=[self.emp1])
        t2 = self.make_task(assignees=[self.emp2])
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
        t1 = self.make_task(assignees=[self.emp1])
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
        t = self.make_task(assignees=[self.emp1])
        t.project = proj
        t.save()
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:task_list'), {'project': proj.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context['tasks']), [t])


class SubtaskTests(BaseSetup):
    def test_add_subtask(self):
        parent = self.make_task(assignees=[self.emp1])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:add_subtask', args=[parent.pk]), {
            'title': 'Con 1', 'assignees': [self.emp1.pk],
            'deadline': '2026-07-01T09:00',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(parent.subtasks.count(), 1)

    def test_subtask_progress(self):
        parent = self.make_task(assignees=[self.emp1])
        s1 = self.make_task(assignees=[self.emp1]); s1.parent = parent; s1.save()
        s2 = self.make_task(assignees=[self.emp1]); s2.parent = parent; s2.save()
        s1.status = Task.Status.DONE; s1.save()
        self.assertEqual(parent.subtask_progress, 50)


class DependencyTests(BaseSetup):
    def test_blocked_task_cannot_be_completed_via_form(self):
        dep = self.make_task(assignees=[self.emp1])  # chưa done
        task = self.make_task(assignees=[self.emp1])
        task.depends_on.add(dep)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:task_detail', args=[task.pk]), {
            'status': Task.Status.DONE, 'progress_percentage': 100,
        })
        self.assertEqual(resp.status_code, 200)  # form lỗi, render lại
        task.refresh_from_db()
        self.assertNotEqual(task.status, Task.Status.DONE)

    def test_kanban_blocked_returns_400(self):
        dep = self.make_task(assignees=[self.emp1])
        task = self.make_task(assignees=[self.emp1])
        task.depends_on.add(dep)
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.DONE,
        })
        self.assertEqual(resp.status_code, 400)


class KanbanTests(BaseSetup):
    def test_kanban_page(self):
        self.make_task(assignees=[self.emp1])
        self.client.login(username='boss', password='pass12345')
        self.assertEqual(self.client.get(reverse('tasks:kanban')).status_code, 200)

    def test_kanban_update_status_ok(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.IN_PROGRESS,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()['ok'])
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)

    def test_kanban_update_others_task_forbidden(self):
        task = self.make_task(assignees=[self.emp2])
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.post(reverse('tasks:kanban_update_status'), {
            'task_id': task.pk, 'status': Task.Status.DONE,
        })
        self.assertEqual(resp.status_code, 403)

    def _kanban_task_ids(self, response):
        ids = set()
        for col in response.context['columns']:
            ids.update(t.pk for t in col['tasks'])
        return ids

    def test_kanban_filter_by_assignee(self):
        t1 = self.make_task(assignees=[self.emp1])
        t2 = self.make_task(assignees=[self.emp2])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:kanban'), {'assignee': self.emp1.pk})
        ids = self._kanban_task_ids(resp)
        self.assertIn(t1.pk, ids)
        self.assertNotIn(t2.pk, ids)

    def test_kanban_filter_by_date_range(self):
        soon = self.make_task(assignees=[self.emp1], deadline=timezone.now() + timedelta(days=1))
        later = self.make_task(assignees=[self.emp1], deadline=timezone.now() + timedelta(days=20))
        self.client.login(username='boss', password='pass12345')
        until = (timezone.now() + timedelta(days=5)).strftime('%Y-%m-%d')
        resp = self.client.get(reverse('tasks:kanban'), {'date_to': until})
        ids = self._kanban_task_ids(resp)
        self.assertIn(soon.pk, ids)
        self.assertNotIn(later.pk, ids)


class CalendarTests(BaseSetup):
    def test_calendar_page_and_feed(self):
        self.make_task(assignees=[self.emp1])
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
        task = self.make_task(assignees=[self.emp1])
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
        task = self.make_task(assignees=[self.emp2])
        self.client.login(username='emp1', password='pass12345')
        upload = SimpleUploadedFile('x.txt', b'x', content_type='text/plain')
        resp = self.client.post(reverse('tasks:attachment_upload', args=[task.pk]), {'file': upload})
        self.assertEqual(resp.status_code, 403)


class RecurringTests(BaseSetup):
    def test_completing_recurring_creates_next_occurrence(self):
        task = self.make_task(
            assignees=[self.emp1],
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
        task = self.make_task(assignees=[self.emp1], recurrence=Task.Recurrence.DAILY)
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
        task = self.make_task(assignees=[self.emp1])
        self.assertTrue(Task.objects.filter(pk=task.pk).exists())


class TeamTests(BaseSetup):
    def test_team_page_lists_members_with_counts(self):
        self.make_task(assignees=[self.emp1])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:team'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('members', resp.context)
        # emp1 có 1 việc
        emp1 = next(m for m in resp.context['members'] if m.username == 'emp1')
        self.assertEqual(emp1.total_tasks, 1)

    def test_team_pagination(self):
        for i in range(25):
            User.objects.create_user(
                username=f'tv{i}', password='pass12345', role=User.Role.EMPLOYEE
            )
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:team'))
        self.assertEqual(len(resp.context['members']), 20)
        self.assertTrue(resp.context['page_obj'].paginator.num_pages >= 2)

    def test_employee_cannot_access_team(self):
        self.client.login(username='emp1', password='pass12345')
        self.assertEqual(self.client.get(reverse('tasks:team')).status_code, 403)


class TaskListPaginationTests(BaseSetup):
    def test_pagination_limits_and_preserves_filter(self):
        for i in range(25):
            self.make_task(title=f'T{i}')
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('tasks:task_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['tasks']), 20)  # trang 1 đủ 20
        self.assertEqual(resp.context['page_obj'].paginator.num_pages, 2)
        # Trang 2 còn 5
        resp2 = self.client.get(reverse('tasks:task_list'), {'page': 2, 'status': ''})
        self.assertEqual(len(resp2.context['tasks']), 5)

    def test_per_page_option(self):
        for i in range(25):
            self.make_task(title=f'T{i}')
        self.client.login(username='boss', password='pass12345')
        # per_page=50 → tất cả 25 việc trên 1 trang
        resp = self.client.get(reverse('tasks:task_list'), {'per_page': 50})
        self.assertEqual(len(resp.context['tasks']), 25)
        self.assertEqual(resp.context['page_obj'].paginator.num_pages, 1)
        # per_page lạ → quay về 20
        resp2 = self.client.get(reverse('tasks:task_list'), {'per_page': 999})
        self.assertEqual(resp2.context['current']['per_page'], 20)


class MultiAssigneeTests(BaseSetup):
    """Giao 1 công việc cho nhiều người."""

    def test_create_task_with_multiple_assignees_notifies_all(self):
        mail.outbox = []
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_create'), {
            'title': 'Việc chung', 'description': '',
            'assignees': [self.emp1.pk, self.emp2.pk],
            'priority': Task.Priority.MEDIUM,
            'deadline': '2026-07-01T09:00',
            'recurrence': Task.Recurrence.NONE,
        })
        self.assertEqual(resp.status_code, 302)
        task = Task.objects.get(title='Việc chung')
        self.assertEqual(task.assignees.count(), 2)
        # Cả hai người đều nhận thông báo ASSIGNED + email
        for emp in (self.emp1, self.emp2):
            self.assertTrue(
                TaskNotification.objects.filter(
                    user=emp, task=task,
                    notification_type=TaskNotification.Type.ASSIGNED,
                ).exists()
            )
        self.assertEqual(len(mail.outbox), 2)

    def test_each_assignee_can_update_status(self):
        task = self.make_task(assignees=[self.emp1, self.emp2])
        # emp2 (cùng được giao) cập nhật được
        self.client.login(username='emp2', password='pass12345')
        resp = self.client.post(
            reverse('tasks:task_detail', args=[task.pk]),
            {'status': Task.Status.IN_PROGRESS, 'progress_percentage': 30},
        )
        self.assertEqual(resp.status_code, 302)
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)

    def test_both_assignees_see_task_in_dashboard(self):
        self.make_task(assignees=[self.emp1, self.emp2])
        for username in ('emp1', 'emp2'):
            self.client.login(username=username, password='pass12345')
            resp = self.client.get(reverse('tasks:dashboard'))
            self.assertEqual(resp.context['stats']['total'], 1)

    def test_non_assignee_cannot_view(self):
        emp3 = User.objects.create_user(
            username='emp3', password='pass12345', role=User.Role.EMPLOYEE, email='e3@x.com'
        )
        task = self.make_task(assignees=[self.emp1, self.emp2])
        self.client.force_login(emp3)
        resp = self.client.get(reverse('tasks:task_detail', args=[task.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_import_multiple_usernames(self):
        csv_content = (
            'title,description,assigned_to,priority,deadline,estimated_hours\n'
            'Việc đôi,,emp1;emp2,high,2026-07-01 09:00,\n'
        ).encode('utf-8')
        upload = SimpleUploadedFile('t.csv', csv_content, content_type='text/csv')
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_import'), {'csv_file': upload})
        self.assertEqual(resp.status_code, 302)
        task = Task.objects.get(title='Việc đôi')
        self.assertEqual(set(task.assignees.all()), {self.emp1, self.emp2})

    def test_bulk_reassign_to_multiple(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_bulk_action'), {
            'task_ids': [task.pk],
            'bulk_action': 'reassign',
            'new_assignee': [self.emp1.pk, self.emp2.pk],
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(set(task.assignees.all()), {self.emp1, self.emp2})


class NavActiveTests(BaseSetup):
    """Tô sáng tab navbar đang chọn + breadcrumb."""

    def test_active_tab_marked_on_own_page(self):
        self.client.login(username='boss', password='pass12345')
        html = self.client.get(reverse('tasks:task_list')).content.decode()
        # Tab "Công việc" active, tab "Tổng quan" không active
        self.assertIn(f'nav-link active" href="{reverse("tasks:task_list")}"', html)
        self.assertIn(f'nav-link " href="{reverse("tasks:dashboard")}"', html)

    def test_child_page_keeps_parent_tab_active(self):
        # Trang chi tiết công việc -> tab cha "Công việc" vẫn sáng
        task = self.make_task()
        self.client.login(username='boss', password='pass12345')
        html = self.client.get(reverse('tasks:task_detail', args=[task.pk])).content.decode()
        self.assertIn(f'nav-link active" href="{reverse("tasks:task_list")}"', html)

    def test_breadcrumb_rendered(self):
        task = self.make_task()
        self.client.login(username='boss', password='pass12345')
        html = self.client.get(reverse('tasks:task_detail', args=[task.pk])).content.decode()
        self.assertIn('app-breadcrumb', html)
        self.assertIn('Tổng quan', html)
        self.assertIn(task.title, html)


class MonthlyRecurrenceTests(BaseSetup):
    """Lặp 'Hàng tháng' phải rơi đúng ngày của tháng kế (không phải +30 ngày)."""

    def test_add_one_month_basic(self):
        dt = timezone.make_aware(timezone.datetime(2026, 1, 15, 9, 0))
        self.assertEqual(add_one_month(dt).date().isoformat(), '2026-02-15')

    def test_add_one_month_clamps_short_month(self):
        # 31/01 -> 28/02 (2026 không nhuận)
        dt = timezone.make_aware(timezone.datetime(2026, 1, 31, 9, 0))
        self.assertEqual(add_one_month(dt).date().isoformat(), '2026-02-28')

    def test_add_one_month_year_rollover(self):
        dt = timezone.make_aware(timezone.datetime(2026, 12, 10, 9, 0))
        self.assertEqual(add_one_month(dt).date().isoformat(), '2027-01-10')

    def test_completing_monthly_uses_calendar_month(self):
        deadline = timezone.make_aware(timezone.datetime(2026, 1, 31, 9, 0))
        task = self.make_task(recurrence=Task.Recurrence.MONTHLY, deadline=deadline)
        task.status = Task.Status.DONE
        task._actor = self.emp1
        task.save()
        nxt = Task.objects.exclude(pk=task.pk).latest('created_at')
        self.assertEqual(nxt.deadline.date().isoformat(), '2026-02-28')


class StatusFanoutTests(BaseSetup):
    """Đổi trạng thái báo cho người giao + mọi người thực hiện + người theo dõi."""

    def test_co_assignee_and_creator_notified(self):
        task = self.make_task(assignees=[self.emp1, self.emp2])
        task.status = Task.Status.IN_PROGRESS
        task._actor = self.emp1  # emp1 đổi trạng thái
        task.save()
        # manager (người giao) và emp2 (đồng người thực hiện) đều được báo
        for u in (self.manager, self.emp2):
            self.assertTrue(
                TaskNotification.objects.filter(
                    user=u, task=task,
                    notification_type=TaskNotification.Type.STATUS_CHANGED,
                ).exists()
            )
        # emp1 (người thao tác) không tự nhận
        self.assertFalse(
            TaskNotification.objects.filter(
                user=self.emp1, task=task,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
            ).exists()
        )

    def test_follower_notified_on_status_change(self):
        emp3 = User.objects.create_user(
            username='emp3', password='pass12345', role=User.Role.EMPLOYEE, email='e3@x.com'
        )
        task = self.make_task(assignees=[self.emp1])
        task.followers.add(emp3)
        task.status = Task.Status.IN_PROGRESS
        task._actor = self.emp1
        task.save()
        self.assertTrue(
            TaskNotification.objects.filter(
                user=emp3, task=task,
                notification_type=TaskNotification.Type.STATUS_CHANGED,
            ).exists()
        )


class FollowToggleTests(BaseSetup):
    def test_follow_and_unfollow(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.force_login(self.emp1)
        url = reverse('tasks:task_follow_toggle', args=[task.pk])
        self.client.post(url)
        self.assertTrue(task.followers.filter(pk=self.emp1.pk).exists())
        self.client.post(url)
        self.assertFalse(task.followers.filter(pk=self.emp1.pk).exists())

    def test_non_viewer_cannot_follow(self):
        emp3 = User.objects.create_user(
            username='emp3', password='pass12345', role=User.Role.EMPLOYEE, email='e3@x.com'
        )
        task = self.make_task(assignees=[self.emp1])
        self.client.force_login(emp3)
        resp = self.client.post(reverse('tasks:task_follow_toggle', args=[task.pk]))
        self.assertEqual(resp.status_code, 403)


class ChecklistTests(BaseSetup):
    def test_assignee_can_add_and_toggle(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.force_login(self.emp1)
        self.client.post(reverse('tasks:checklist_add', args=[task.pk]), {'text': 'Bước 1'})
        item = task.checklist.get()
        self.assertEqual(item.text, 'Bước 1')
        resp = self.client.post(reverse('tasks:checklist_toggle', args=[item.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()['is_done'])
        item.refresh_from_db()
        self.assertTrue(item.is_done)

    def test_checklist_progress_property(self):
        task = self.make_task()
        ChecklistItem.objects.create(task=task, text='a', is_done=True)
        ChecklistItem.objects.create(task=task, text='b', is_done=False)
        self.assertEqual(task.checklist_progress, {'done': 1, 'total': 2, 'percent': 50})

    def test_non_assignee_cannot_modify_checklist(self):
        emp3 = User.objects.create_user(
            username='emp3', password='pass12345', role=User.Role.EMPLOYEE, email='e3@x.com'
        )
        task = self.make_task(assignees=[self.emp1])
        self.client.force_login(emp3)
        resp = self.client.post(reverse('tasks:checklist_add', args=[task.pk]), {'text': 'x'})
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(task.checklist.count(), 0)

    def test_delete_item(self):
        task = self.make_task(assignees=[self.emp1])
        item = ChecklistItem.objects.create(task=task, text='a')
        self.client.force_login(self.emp1)
        self.client.post(reverse('tasks:checklist_delete', args=[item.pk]))
        self.assertFalse(ChecklistItem.objects.filter(pk=item.pk).exists())


class CloneTaskTests(BaseSetup):
    def test_clone_copies_assignees_and_checklist(self):
        task = self.make_task(assignees=[self.emp1, self.emp2], status=Task.Status.DONE)
        ChecklistItem.objects.create(task=task, text='a', is_done=True)
        new_task = clone_task(task, self.manager)
        self.assertEqual(set(new_task.assignees.all()), {self.emp1, self.emp2})
        self.assertEqual(new_task.status, Task.Status.NEW)
        self.assertTrue(new_task.title.endswith('(bản sao)'))
        # Checklist được sao chép nhưng tick về chưa xong
        self.assertEqual(new_task.checklist.count(), 1)
        self.assertFalse(new_task.checklist.get().is_done)

    def test_clone_view_requires_manage_tasks(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.force_login(self.emp1)
        resp = self.client.post(reverse('tasks:task_clone', args=[task.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_clone_view_redirects_to_edit(self):
        task = self.make_task(assignees=[self.emp1])
        self.client.login(username='boss', password='pass12345')
        resp = self.client.post(reverse('tasks:task_clone', args=[task.pk]))
        self.assertEqual(resp.status_code, 302)
        new_task = Task.objects.exclude(pk=task.pk).latest('created_at')
        self.assertEqual(resp.url, reverse('tasks:task_edit', args=[new_task.pk]))


class RecurrenceFormTests(BaseSetup):
    """Validate ngày kết thúc lặp lại trong TaskForm (B2)."""

    def _data(self, recurrence, until):
        deadline = timezone.now() + timedelta(days=2)
        data = {
            'title': 'Việc lặp',
            'description': '',
            'assignees': [self.emp1.pk],
            'priority': Task.Priority.MEDIUM,
            'deadline': deadline.strftime('%Y-%m-%dT%H:%M'),
            'recurrence': recurrence,
        }
        if until is not None:
            data['recurrence_until'] = until
        return data, deadline

    def test_recurrence_requires_until(self):
        data, _ = self._data(Task.Recurrence.WEEKLY, None)
        form = TaskForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn('recurrence_until', form.errors)

    def test_recurrence_until_before_deadline_invalid(self):
        # Hạn chót là +2 ngày, nhưng ngày kết thúc lặp lại đặt trong quá khứ.
        until = (timezone.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        data, _ = self._data(Task.Recurrence.WEEKLY, until)
        form = TaskForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn('recurrence_until', form.errors)

    def test_recurrence_until_after_deadline_valid(self):
        until = (timezone.now() + timedelta(days=30)).strftime('%Y-%m-%d')
        data, _ = self._data(Task.Recurrence.WEEKLY, until)
        form = TaskForm(data=data)
        self.assertTrue(form.is_valid(), form.errors)

    def test_no_recurrence_until_not_required(self):
        data, _ = self._data(Task.Recurrence.NONE, None)
        form = TaskForm(data=data)
        self.assertTrue(form.is_valid(), form.errors)


class OccurrenceIdempotencyTests(BaseSetup):
    """create_next_occurrence chỉ sinh occurrence một lần (B1)."""

    def test_second_call_returns_none(self):
        task = self.make_task(recurrence=Task.Recurrence.DAILY)
        first = create_next_occurrence(task)
        self.assertIsNotNone(first)
        task.refresh_from_db()
        second = create_next_occurrence(task)
        self.assertIsNone(second)


class DefaultPreferenceNotifyTests(BaseSetup):
    """Người nhận chưa có NotificationPreference vẫn được thông báo (A1)."""

    def test_status_change_emails_recipient_without_preference(self):
        # emp1 (assignee) và manager chưa tạo NotificationPreference nào
        task = self.make_task(assignees=[self.emp1])
        self.assertFalse(
            NotificationPreference.objects.filter(user=self.emp1).exists()
        )
        mail.outbox = []
        task.status = Task.Status.IN_PROGRESS
        task._actor = self.manager  # manager đổi → emp1 nhận thông báo
        task.save()
        self.assertTrue(
            TaskNotification.objects.filter(
                user=self.emp1, notification_type=TaskNotification.Type.STATUS_CHANGED
            ).exists()
        )
        # Mặc định pref = True nên vẫn gửi email
        self.assertEqual(len(mail.outbox), 1)
