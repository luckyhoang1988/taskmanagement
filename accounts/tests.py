from unittest import mock

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.ad import parse_display_name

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


class UserListPaginationTests(BaseSetup):
    """Phân trang trang quản lý người dùng (25 người/trang)."""

    def setUp(self):
        super().setUp()
        # Tạo dư người dùng để có nhiều hơn 1 trang (đã có boss + emp = 2).
        for i in range(30):
            User.objects.create_user(
                username=f'nv{i:02d}', password=PASSWORD,
                role=User.Role.EMPLOYEE, department='Phòng IT',
            )
        self.client.force_login(self.manager)

    def test_first_page_limits_to_25(self):
        resp = self.client.get(reverse('accounts:user_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['users']), 25)
        self.assertTrue(resp.context['page_obj'].has_next())

    def test_second_page_holds_remainder(self):
        resp = self.client.get(reverse('accounts:user_list'), {'page': 2})
        self.assertEqual(resp.context['page_obj'].number, 2)
        self.assertFalse(resp.context['page_obj'].has_next())

    def test_filter_preserved_across_pages(self):
        """filter_qs giữ mọi bộ lọc (gồm department) khi chuyển trang."""
        resp = self.client.get(reverse('accounts:user_list'), {
            'department': 'Phòng IT', 'page': 1,
        })
        self.assertIn('department=Ph', resp.context['filter_qs'])
        self.assertNotIn('page', resp.context['filter_qs'])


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


class ParseDisplayNameTests(TestCase):
    """Tách displayName AD thành (họ tên, phòng ban)."""

    def test_strip_dept_prefix(self):
        self.assertEqual(parse_display_name('ZP-IT Nguyễn Hồ Thắng', 'y260013'),
                         ('Nguyễn Hồ Thắng', 'ZP-IT'))

    def test_no_prefix_keeps_full(self):
        self.assertEqual(parse_display_name('Trần Văn A', 'tva'), ('Trần Văn A', ''))

    def test_empty_falls_back_to_sam(self):
        self.assertEqual(parse_display_name('', 'zpit01'), ('zpit01', ''))

    def test_prefix_only_falls_back_to_sam(self):
        # displayName chỉ có mã phòng ban, không có tên → dùng sam làm tên.
        self.assertEqual(parse_display_name('ZP-IT', 'zpit004'), ('zpit004', ''))


# Dữ liệu AD giả lập cho test (không chạm mạng).
def fake_members(*members):
    return list(members)


def _m(username, full_name='', email='', department=''):
    return {'username': username, 'full_name': full_name or username,
            'email': email, 'department': department}


@override_settings(AD_SERVER='ldap://dc.test', AD_DOMAIN='test.local',
                   AD_BASE_DN='DC=test,DC=local', AD_ENABLED=True,
                   AD_USERNAME_REGEX='')
class SyncAdUsersCommandTests(TestCase):
    """Command sync_ad_users: tạo/cập nhật/khoá tài khoản nguồn AD."""

    def _run(self, members, **opts):
        with mock.patch(
            'accounts.management.commands.sync_ad_users.get_ad_members',
            return_value=members,
        ):
            call_command('sync_ad_users', groups=['ZP-IT'], **opts)

    def test_create_new_ad_user(self):
        self._run([_m('y260013', 'Nguyễn Hồ Thắng', department='ZP-IT')])
        u = User.objects.get(username='y260013')
        self.assertTrue(u.ad_synced)
        self.assertEqual(u.role, User.Role.EMPLOYEE)
        self.assertEqual(u.first_name, 'Nguyễn Hồ Thắng')
        self.assertEqual(u.department, 'ZP-IT')
        self.assertTrue(u.is_active)
        # Đăng nhập qua AD → không có mật khẩu local dùng được.
        self.assertFalse(u.has_usable_password())

    def test_username_lowercased(self):
        self._run([_m('Y260013')])
        self.assertTrue(User.objects.filter(username='y260013').exists())

    def test_update_existing_user_name(self):
        User.objects.create(username='y260013', first_name='Cũ', ad_synced=True)
        self._run([_m('y260013', 'Tên Mới')])
        self.assertEqual(User.objects.get(username='y260013').first_name, 'Tên Mới')

    def test_deactivate_member_who_left_group(self):
        User.objects.create(username='cu1', ad_synced=True, is_active=True)
        self._run([_m('moi1')])
        self.assertFalse(User.objects.get(username='cu1').is_active)
        self.assertTrue(User.objects.get(username='moi1').is_active)

    def test_no_deactivate_flag_keeps_active(self):
        User.objects.create(username='cu1', ad_synced=True, is_active=True)
        self._run([_m('moi1')], no_deactivate=True)
        self.assertTrue(User.objects.get(username='cu1').is_active)

    def test_reactivate_returning_member(self):
        User.objects.create(username='back', ad_synced=True, is_active=False)
        self._run([_m('back')])
        self.assertTrue(User.objects.get(username='back').is_active)

    def test_local_user_untouched(self):
        """Tài khoản local (không ad_synced) không bị khoá dù không có trong AD."""
        local = User.objects.create(username='manager_local', ad_synced=False, is_active=True)
        self._run([_m('aiđó')])
        self.assertTrue(User.objects.get(pk=local.pk).is_active)

    def test_dry_run_writes_nothing(self):
        self._run([_m('y260013')], dry_run=True)
        self.assertFalse(User.objects.filter(username='y260013').exists())

    @override_settings(AD_USERNAME_REGEX=r'^[a-z]\d{6}$')
    def test_username_regex_filters_service_accounts(self):
        """Chỉ giữ tài khoản đúng dạng mã NV, bỏ service account."""
        self._run([_m('y260013'), _m('vnbackup'), _m('v260154'), _m('zp-scan')])
        self.assertTrue(User.objects.filter(username='y260013').exists())
        self.assertTrue(User.objects.filter(username='v260154').exists())
        self.assertFalse(User.objects.filter(username='vnbackup').exists())
        self.assertFalse(User.objects.filter(username='zp-scan').exists())


@override_settings(AD_SERVER='ldap://dc.test', AD_DOMAIN='test.local', AD_ENABLED=True)
class ADBackendTests(TestCase):
    """ADBackend xác thực user nguồn AD; tài khoản local rơi xuống ModelBackend."""

    def setUp(self):
        self.ad_user = User.objects.create(username='y260013', ad_synced=True, is_active=True)
        self.ad_user.set_unusable_password()
        self.ad_user.save()
        self.local = User.objects.create_user(
            username='boss', password=PASSWORD, role=User.Role.MANAGER
        )

    @mock.patch('accounts.auth_backends.check_credentials', return_value=True)
    def test_ad_user_authenticates_with_correct_ad_password(self, _chk):
        u = authenticate(username='y260013', password='dung-mat-khau-ad')
        self.assertEqual(u, self.ad_user)

    @mock.patch('accounts.auth_backends.check_credentials', return_value=False)
    def test_ad_user_rejected_with_wrong_password(self, _chk):
        self.assertIsNone(authenticate(username='y260013', password='sai'))

    @mock.patch('accounts.auth_backends.check_credentials', return_value=True)
    def test_inactive_ad_user_cannot_login(self, _chk):
        self.ad_user.is_active = False
        self.ad_user.save()
        self.assertIsNone(authenticate(username='y260013', password='gì-cũng-được'))

    @mock.patch('accounts.auth_backends.check_credentials')
    def test_local_user_uses_model_backend_not_ad(self, chk):
        """Manager local đăng nhập bằng mật khẩu local, không gọi sang AD."""
        u = authenticate(username='boss', password=PASSWORD)
        self.assertEqual(u, self.local)
        chk.assert_not_called()

    @override_settings(AD_ENABLED=False)
    @mock.patch('accounts.auth_backends.check_credentials', return_value=True)
    def test_ad_disabled_skips_backend(self, chk):
        self.assertIsNone(authenticate(username='y260013', password='x'))
        chk.assert_not_called()
