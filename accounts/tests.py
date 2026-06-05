from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PASSWORD = 'Matkhau@2026'


def grant(user, app_label, codename):
    perm = Permission.objects.get(content_type__app_label=app_label, codename=codename)
    user.user_permissions.add(perm)
    return User.objects.get(pk=user.pk)  # nạp lại để xóa cache quyền


class BaseSetup(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username='boss', password=PASSWORD, role=User.Role.MANAGER
        )
        self.emp = User.objects.create_user(
            username='emp', password=PASSWORD, role=User.Role.EMPLOYEE
        )


class PermissionModelTests(BaseSetup):
    def test_manager_has_all_capabilities(self):
        """Manager (role) tự thuộc nhóm 'Quản lý' và có đủ 5 capability."""
        for perm in ['accounts.manage_users', 'tasks.manage_tasks', 'tasks.manage_team',
                     'tasks.view_reports', 'tasks.manage_projects']:
            self.assertTrue(self.manager.has_perm(perm), perm)

    def test_employee_has_no_capability(self):
        self.assertFalse(self.emp.has_perm('tasks.manage_tasks'))
        self.assertFalse(self.emp.has_perm('accounts.manage_users'))

    def test_role_change_syncs_group(self):
        """Đổi role employee→manager thì có quyền; ngược lại thì mất."""
        self.emp.role = User.Role.MANAGER
        self.emp.save()
        emp = User.objects.get(pk=self.emp.pk)
        self.assertTrue(emp.has_perm('tasks.manage_tasks'))

        emp.role = User.Role.EMPLOYEE
        emp.save()
        emp = User.objects.get(pk=emp.pk)
        self.assertFalse(emp.has_perm('tasks.manage_tasks'))

    def test_individual_capability_grant(self):
        """Cấp quyền lẻ cho employee không biến họ thành manager toàn quyền."""
        emp = grant(self.emp, 'tasks', 'view_reports')
        self.assertTrue(emp.has_perm('tasks.view_reports'))
        self.assertFalse(emp.has_perm('tasks.manage_tasks'))


class AccessControlTests(BaseSetup):
    def test_employee_forbidden_user_list(self):
        self.client.force_login(self.emp)
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(resp.status_code, 403)

    def test_manager_can_access_user_list(self):
        self.client.force_login(self.manager)
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(resp.status_code, 200)

    def test_granted_employee_can_manage_users(self):
        emp = grant(self.emp, 'accounts', 'manage_users')
        self.client.force_login(emp)
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(resp.status_code, 200)

    def test_view_reports_grant_opens_reports_only(self):
        emp = grant(self.emp, 'tasks', 'view_reports')
        self.client.force_login(emp)
        self.assertEqual(self.client.get(reverse('reports:dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('tasks:task_create')).status_code, 403)


class ChangePasswordTests(BaseSetup):
    """Mọi user (gồm nhân viên) tự đổi mật khẩu trên trang Hồ sơ."""

    def test_employee_can_change_own_password(self):
        self.client.force_login(self.emp)
        resp = self.client.post(reverse('accounts:profile'), {
            'change_password': '1',
            'old_password': PASSWORD,
            'new_password1': 'MoiCuaToi@2026',
            'new_password2': 'MoiCuaToi@2026',
        })
        self.assertEqual(resp.status_code, 302)
        emp = User.objects.get(pk=self.emp.pk)
        self.assertTrue(emp.check_password('MoiCuaToi@2026'))

    def test_change_password_keeps_session(self):
        """Sau khi đổi mật khẩu vẫn còn đăng nhập (không bị đá ra)."""
        self.client.force_login(self.emp)
        self.client.post(reverse('accounts:profile'), {
            'change_password': '1',
            'old_password': PASSWORD,
            'new_password1': 'MoiCuaToi@2026',
            'new_password2': 'MoiCuaToi@2026',
        })
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)

    def test_wrong_old_password_rejected(self):
        self.client.force_login(self.emp)
        resp = self.client.post(reverse('accounts:profile'), {
            'change_password': '1',
            'old_password': 'sai-mat-khau',
            'new_password1': 'MoiCuaToi@2026',
            'new_password2': 'MoiCuaToi@2026',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(User.objects.get(pk=self.emp.pk).check_password(PASSWORD))

    def test_password_mismatch_rejected(self):
        self.client.force_login(self.emp)
        resp = self.client.post(reverse('accounts:profile'), {
            'change_password': '1',
            'old_password': PASSWORD,
            'new_password1': 'MoiCuaToi@2026',
            'new_password2': 'Khac@2026',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(User.objects.get(pk=self.emp.pk).check_password(PASSWORD))


class UserCrudTests(BaseSetup):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager)

    def test_create_user_hashes_password_and_sets_capability(self):
        cap = Permission.objects.get(content_type__app_label='tasks', codename='view_reports')
        resp = self.client.post(reverse('accounts:user_create'), {
            'username': 'newbie', 'first_name': 'Tân', 'last_name': 'Binh',
            'email': 'newbie@ittms.local', 'role': User.Role.EMPLOYEE,
            'department': 'IT', 'position': '', 'phone': '',
            'password1': PASSWORD, 'password2': PASSWORD,
            'capabilities': [cap.pk],
        })
        self.assertEqual(resp.status_code, 302)
        u = User.objects.get(username='newbie')
        self.assertTrue(u.check_password(PASSWORD))
        self.assertTrue(u.has_perm('tasks.view_reports'))
        self.assertFalse(u.has_perm('tasks.manage_tasks'))

    def test_create_user_password_mismatch(self):
        resp = self.client.post(reverse('accounts:user_create'), {
            'username': 'x', 'role': User.Role.EMPLOYEE,
            'password1': PASSWORD, 'password2': 'khac@2026',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='x').exists())

    def test_edit_user_change_role(self):
        resp = self.client.post(reverse('accounts:user_edit', args=[self.emp.pk]), {
            'username': self.emp.username, 'first_name': '', 'last_name': '',
            'email': '', 'role': User.Role.MANAGER, 'department': '', 'position': '',
            'phone': '', 'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        emp = User.objects.get(pk=self.emp.pk)
        self.assertEqual(emp.role, User.Role.MANAGER)
        self.assertTrue(emp.has_perm('tasks.manage_tasks'))

    def test_reset_password(self):
        resp = self.client.post(reverse('accounts:user_reset_password', args=[self.emp.pk]), {
            'password1': 'MoiToanh@99', 'password2': 'MoiToanh@99',
        })
        self.assertEqual(resp.status_code, 302)
        emp = User.objects.get(pk=self.emp.pk)
        self.assertTrue(emp.check_password('MoiToanh@99'))

    def test_toggle_active(self):
        resp = self.client.post(reverse('accounts:user_toggle_active', args=[self.emp.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(User.objects.get(pk=self.emp.pk).is_active)

    def test_delete_user_without_tasks(self):
        resp = self.client.post(reverse('accounts:user_delete', args=[self.emp.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(User.objects.filter(pk=self.emp.pk).exists())


class GuardTests(BaseSetup):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager)

    def test_cannot_self_deactivate_via_toggle(self):
        resp = self.client.post(reverse('accounts:user_toggle_active', args=[self.manager.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(User.objects.get(pk=self.manager.pk).is_active)

    def test_cannot_self_remove_manage_users(self):
        """Tự hạ role về employee + không tự cấp lại manage_users → bị chặn."""
        resp = self.client.post(reverse('accounts:user_edit', args=[self.manager.pk]), {
            'username': self.manager.username, 'first_name': '', 'last_name': '',
            'email': '', 'role': User.Role.EMPLOYEE, 'department': '', 'position': '',
            'phone': '', 'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(User.objects.get(pk=self.manager.pk).role, User.Role.MANAGER)

    def test_last_manager_cannot_be_locked(self):
        """Employee có quyền manage_users không thể khóa Quản lý duy nhất."""
        helper = grant(self.emp, 'accounts', 'manage_users')
        self.client.force_login(helper)
        resp = self.client.post(reverse('accounts:user_toggle_active', args=[self.manager.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(User.objects.get(pk=self.manager.pk).is_active)


class SuperuserProtectionTests(BaseSetup):
    """Manager thường không được nhìn thấy/thao tác tài khoản superuser kỹ thuật."""

    def setUp(self):
        super().setUp()
        self.root = User.objects.create_superuser(
            username='root', password=PASSWORD, email='root@ittms.local'
        )
        self.client.force_login(self.manager)

    def test_superuser_hidden_from_list_for_manager(self):
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertNotIn(self.root, resp.context['users'])

    def test_superuser_visible_to_superuser(self):
        self.client.force_login(self.root)
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertIn(self.root, resp.context['users'])

    def test_manager_cannot_edit_superuser(self):
        resp = self.client.get(reverse('accounts:user_edit', args=[self.root.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_manager_cannot_reset_superuser_password(self):
        resp = self.client.post(reverse('accounts:user_reset_password', args=[self.root.pk]), {
            'password1': 'Chiem@2026', 'password2': 'Chiem@2026',
        })
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(User.objects.get(pk=self.root.pk).check_password(PASSWORD))

    def test_manager_cannot_toggle_superuser(self):
        resp = self.client.post(reverse('accounts:user_toggle_active', args=[self.root.pk]))
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(User.objects.get(pk=self.root.pk).is_active)

    def test_manager_cannot_delete_superuser(self):
        resp = self.client.post(reverse('accounts:user_delete', args=[self.root.pk]))
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.root.pk).exists())

    def test_superuser_can_edit_another_superuser(self):
        self.client.force_login(self.root)
        resp = self.client.get(reverse('accounts:user_edit', args=[self.root.pk]))
        self.assertEqual(resp.status_code, 200)
