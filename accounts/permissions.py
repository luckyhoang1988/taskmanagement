"""Định nghĩa tập quyền chi tiết (capability) của ITTMS và 2 nhóm mặc định.

Hệ thống dùng Group + Permission gốc của Django (không thêm thư viện). Mỗi
capability là một Permission gắn với một model có sẵn; gom lại thành nhóm
"Quản lý" (đủ quyền) và "Nhân viên" (không quyền capability nào).

LƯU Ý: data migration tạo nhóm/quyền KHÔNG import file này (migration là bản
chụp, phải tự chứa dữ liệu). File này phục vụ runtime: forms lọc checkbox quyền,
seed, và signal đồng bộ nhóm theo role.
"""

# (app_label, model, codename, nhãn hiển thị)
CAPABILITIES = [
    ('accounts', 'user', 'manage_users', 'Quản lý người dùng & phân quyền'),
    ('tasks', 'task', 'manage_tasks', 'Quản lý công việc của mọi người'),
    ('tasks', 'task', 'manage_team', 'Xem thông tin nhóm'),
    ('tasks', 'task', 'view_reports', 'Xem & xuất báo cáo'),
    ('tasks', 'project', 'manage_projects', 'Quản lý dự án'),
]

MANAGER_GROUP = 'Quản lý'
EMPLOYEE_GROUP = 'Nhân viên'


def capability_codenames():
    """Danh sách codename dạng 'app_label.codename' của toàn bộ capability."""
    return [f'{app}.{code}' for app, _model, code, _name in CAPABILITIES]
