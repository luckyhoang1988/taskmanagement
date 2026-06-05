"""Tiện ích truy vấn Active Directory qua LDAP (thư viện ldap3).

Hai việc chính:
- `get_ad_members(groups)`: lấy danh sách nhân viên thuộc các group AD (cho command
  sync_ad_users). Bind bằng tài khoản service (AD_BIND_DN/AD_BIND_PASSWORD).
- `check_credentials(username, password)`: bind thử bằng chính tài khoản người dùng
  để xác thực đăng nhập (cho ADBackend).

Cấu hình đọc từ settings (.env). AD công ty (BESTPACIFIC.COM) cấu hình tối giản:
KHÔNG có attribute employeeID/mail → mã nhân viên chính là sAMAccountName.
"""

import logging
import re

from django.conf import settings

logger = logging.getLogger(__name__)

# Tiền tố mã phòng ban trong displayName, vd "ZP-IT Nguyễn Hồ Thắng" → dept "ZP-IT".
# Mẫu: chuỗi in hoa/chữ số có dấu '-' đứng đầu, theo sau là khoảng trắng.
_DEPT_PREFIX = re.compile(r'^([A-Z0-9]+-[A-Z0-9]+)\s+(.*)$')
# displayName chỉ gồm mã phòng ban (vd "ZP-IT"), không có tên người.
_DEPT_ONLY = re.compile(r'^[A-Z0-9]+-[A-Z0-9]+$')


def parse_display_name(display, sam):
    """Tách displayName thành (họ tên, phòng ban).

    Trả về full_name (đã bỏ tiền tố phòng ban) và department. Nếu không match
    mẫu tiền tố thì full_name = toàn bộ display (hoặc sam nếu trống), dept = ''.
    """
    display = (display or '').strip()
    if not display or _DEPT_ONLY.match(display):
        return sam, ''
    m = _DEPT_PREFIX.match(display)
    if m:
        dept, name = m.group(1), m.group(2).strip()
        return (name or sam), dept
    return display, ''


def _server():
    from ldap3 import Server, ALL
    return Server(settings.AD_SERVER, get_info=ALL)


def get_ad_members(groups):
    """Trả về list dict {username, full_name, email, department} cho thành viên các group.

    `groups` là list tên group (cn). Gộp thành viên của tất cả group, loại trùng theo
    username. Bind bằng tài khoản service cấu hình trong settings.
    """
    from ldap3 import Connection, SUBTREE

    if not settings.AD_SERVER or not settings.AD_BASE_DN:
        raise RuntimeError(
            'Chưa cấu hình AD_SERVER/AD_BASE_DN trong .env — không thể đồng bộ AD.'
        )

    conn = Connection(
        _server(),
        user=settings.AD_BIND_DN or None,
        password=settings.AD_BIND_PASSWORD or None,
        auto_bind=True,
    )
    try:
        members = {}
        for group in groups:
            group_dn = _find_group_dn(conn, group)
            if not group_dn:
                logger.warning('Không tìm thấy group AD: %s', group)
                continue
            conn.search(
                search_base=settings.AD_BASE_DN,
                search_filter=f'(&(objectClass=user)(memberOf={group_dn}))',
                search_scope=SUBTREE,
                attributes=['sAMAccountName', 'displayName', 'mail'],
                paged_size=500,
            )
            for entry in conn.entries:
                sam = str(entry.sAMAccountName) if 'sAMAccountName' in entry else ''
                if not sam:
                    continue
                username = sam.strip().lower()
                display = str(entry.displayName) if 'displayName' in entry else ''
                full_name, department = parse_display_name(display, sam)
                members[username] = {
                    'username': username,
                    'full_name': full_name,
                    'email': str(entry.mail) if 'mail' in entry and entry.mail else '',
                    'department': department,
                }
        return list(members.values())
    finally:
        conn.unbind()


def _find_group_dn(conn, group_cn):
    from ldap3 import SUBTREE

    conn.search(
        search_base=settings.AD_BASE_DN,
        search_filter=f'(&(objectClass=group)(cn={group_cn}))',
        search_scope=SUBTREE,
        attributes=['distinguishedName'],
    )
    if conn.entries:
        return str(conn.entries[0].distinguishedName)
    return None


def check_credentials(username, password):
    """Bind thử lên AD bằng tài khoản người dùng. True nếu mật khẩu đúng.

    Chặn mật khẩu rỗng (AD cho phép anonymous bind với mật khẩu rỗng → phải loại).
    """
    from ldap3 import Connection

    if not username or not password:
        return False
    if not settings.AD_SERVER or not settings.AD_DOMAIN:
        return False
    upn = f'{username}@{settings.AD_DOMAIN}'
    try:
        conn = Connection(_server(), user=upn, password=password, auto_bind=True)
        conn.unbind()
        return True
    except Exception as exc:  # ldap3 ném LDAPException khi sai mật khẩu/không kết nối
        logger.info('Xác thực AD thất bại cho %s: %s', username, exc)
        return False
