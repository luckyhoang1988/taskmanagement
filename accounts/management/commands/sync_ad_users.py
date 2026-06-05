"""Đồng bộ nhân viên từ group Active Directory vào ITTMS.

- Lấy thành viên các group cấu hình ở AD_USER_GROUPS (hoặc --groups).
- Tạo mới / cập nhật User: username = sAMAccountName (mã nhân viên), họ tên từ
  displayName, đánh dấu ad_synced=True, role=employee (chỉ set khi tạo mới — không
  hạ quyền người đã được nâng manager thủ công). User nguồn AD đăng nhập bằng mật
  khẩu AD (LDAP) nên đặt mật khẩu local "không dùng được".
- Ai từng đồng bộ từ AD nhưng nay không còn trong group → khoá (is_active=False),
  trừ khi --no-deactivate. KHÔNG đụng tới tài khoản local hay superuser.

Ví dụ:
    venv\\Scripts\\python.exe manage.py sync_ad_users
    venv\\Scripts\\python.exe manage.py sync_ad_users --groups ZP-IT --dry-run
"""

import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.ad import get_ad_members

User = get_user_model()


class Command(BaseCommand):
    help = 'Đồng bộ nhân viên từ group AD vào ITTMS (tạo/cập nhật/khoá tài khoản).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--groups', nargs='+', metavar='CN',
            help='Tên group AD cần đồng bộ (ghi đè AD_USER_GROUPS trong .env).',
        )
        parser.add_argument(
            '--no-deactivate', action='store_true',
            help='Không khoá tài khoản của người đã rời group.',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Chỉ in ra thay đổi dự kiến, không ghi DB.',
        )

    def handle(self, *args, **options):
        if not settings.AD_ENABLED:
            raise CommandError(
                'Chưa bật AD: đặt AD_SERVER và AD_DOMAIN trong .env trước khi đồng bộ.'
            )
        groups = options.get('groups') or settings.AD_USER_GROUPS
        if not groups:
            raise CommandError(
                'Chưa khai báo group: dùng --groups hoặc đặt AD_USER_GROUPS trong .env.'
            )
        dry_run = options['dry_run']

        self.stdout.write(f'Đang đọc thành viên các group AD: {", ".join(groups)} ...')
        members = get_ad_members(groups)
        self.stdout.write(f'AD trả về {len(members)} tài khoản.')

        # Lọc bỏ tài khoản service/hệ thống lẫn trong group (theo AD_USERNAME_REGEX).
        if settings.AD_USERNAME_REGEX:
            rx = re.compile(settings.AD_USERNAME_REGEX)
            kept = [m for m in members if rx.match(m['username'].strip().lower())]
            self.stdout.write(
                f'Lọc theo AD_USERNAME_REGEX: giữ {len(kept)}, bỏ {len(members) - len(kept)}.'
            )
            members = kept

        seen = set()
        created = updated = reactivated = 0
        for m in members:
            username = m['username'].strip().lower()
            m['username'] = username
            seen.add(username)
            try:
                user = User.objects.get(username=username)
                changed = self._update_user(user, m, dry_run)
                if changed:
                    updated += 1
                if user.ad_synced and not user.is_active:
                    # Quay lại group sau khi bị khoá → mở lại.
                    if not dry_run:
                        user.is_active = True
                        user.save(update_fields=['is_active'])
                    reactivated += 1
                    self.stdout.write(self.style.SUCCESS(f'  + Mở lại: {username}'))
            except User.DoesNotExist:
                self._create_user(m, dry_run)
                created += 1
                self.stdout.write(self.style.SUCCESS(f'  + Tạo mới: {username}'))

        deactivated = 0
        if not options['no_deactivate']:
            deactivated = self._deactivate_missing(seen, dry_run)

        prefix = '[DRY-RUN] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefix}Hoàn tất: tạo {created}, cập nhật {updated}, '
            f'mở lại {reactivated}, khoá {deactivated}.'
        ))

    def _create_user(self, data, dry_run):
        if dry_run:
            return
        user = User(
            username=data['username'],
            first_name=data['full_name'],
            email=data['email'],
            department=data['department'],
            role=User.Role.EMPLOYEE,
            ad_synced=True,
        )
        # Đăng nhập qua AD (LDAP) nên không có mật khẩu local dùng được.
        user.set_unusable_password()
        user.save()

    def _update_user(self, user, data, dry_run):
        """Cập nhật họ tên/email/phòng ban + đảm bảo cờ ad_synced. Trả True nếu có đổi."""
        fields = {
            'first_name': data['full_name'],
            'email': data['email'],
            'department': data['department'],
        }
        changed = [f for f, v in fields.items() if getattr(user, f) != v]
        if not user.ad_synced:
            changed.append('ad_synced')
        if not changed:
            return False
        if not dry_run:
            for f, v in fields.items():
                setattr(user, f, v)
            user.ad_synced = True
            user.save(update_fields=changed)
        return True

    def _deactivate_missing(self, seen, dry_run):
        """Khoá user nguồn AD còn active nhưng không còn trong group. Bỏ qua superuser."""
        stale = User.objects.filter(
            ad_synced=True, is_active=True, is_superuser=False
        ).exclude(username__in=seen)
        count = 0
        for user in stale:
            count += 1
            self.stdout.write(self.style.WARNING(f'  - Khoá: {user.username}'))
            if not dry_run:
                user.is_active = False
                user.save(update_fields=['is_active'])
        return count
