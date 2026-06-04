from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tasks.models import Task
from reports import stats

User = get_user_model()


class ReportSetup(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username='boss', password='pass12345', role=User.Role.MANAGER, email='b@x.com'
        )
        self.emp = User.objects.create_user(
            username='emp1', password='pass12345', role=User.Role.EMPLOYEE, email='e@x.com'
        )
        now = timezone.now()
        # 1 task done đúng hạn, 1 task done trễ, 1 task quá hạn chưa xong
        self.t_done_on_time = Task.objects.create(
            title='A', assigned_to=self.emp, created_by=self.manager,
            deadline=now + timedelta(days=1),
        )
        self.t_done_on_time.status = Task.Status.DONE
        self.t_done_on_time.save()  # completed_at = now <= deadline

        overdue = Task.objects.create(
            title='B', assigned_to=self.emp, created_by=self.manager,
            deadline=now - timedelta(days=1),
        )
        self.overdue = overdue


class StatsTests(ReportSetup):
    def test_overall_summary(self):
        s = stats.overall_summary()
        self.assertEqual(s['total'], 2)
        self.assertEqual(s['done'], 1)
        self.assertEqual(s['overdue'], 1)
        self.assertEqual(s['completion_rate'], 50.0)
        self.assertEqual(s['on_time_rate'], 100.0)

    def test_productivity_by_employee(self):
        rows = stats.productivity_by_employee()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['total'], 2)
        self.assertEqual(rows[0]['done'], 1)

    def test_status_distribution_sums(self):
        dist = stats.status_distribution()
        self.assertEqual(sum(d['value'] for d in dist), 2)


class ReportAccessTests(ReportSetup):
    def test_manager_can_view_report(self):
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('reports:dashboard'))
        self.assertEqual(resp.status_code, 200)

    def test_employee_cannot_view_report(self):
        self.client.login(username='emp1', password='pass12345')
        resp = self.client.get(reverse('reports:dashboard'))
        self.assertEqual(resp.status_code, 403)

    def test_export_excel(self):
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('reports:export_excel'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('spreadsheetml', resp['Content-Type'])

    def test_export_pdf(self):
        self.client.login(username='boss', password='pass12345')
        resp = self.client.get(reverse('reports:export_pdf'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
