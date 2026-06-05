from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from tasks.decorators import permission_required_ittms

from .forms import (
    ChangePasswordForm,
    ProfileForm,
    SetPasswordAdminForm,
    UserCreateForm,
    UserEditForm,
)
from .models import User

MANAGE_USERS = 'accounts.manage_users'


@login_required
def profile(request):
    """Xem & cập nhật thông tin cá nhân; tự đổi mật khẩu (mọi user, gồm nhân viên)."""
    form = ProfileForm(instance=request.user)
    password_form = ChangePasswordForm(user=request.user)
    if request.method == 'POST':
        if 'change_password' in request.POST:
            password_form = ChangePasswordForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                # Giữ phiên đăng nhập sau khi đổi mật khẩu (tránh bị đăng xuất).
                update_session_auth_hash(request, user)
                messages.success(request, 'Đã đổi mật khẩu.')
                return redirect('accounts:profile')
        else:
            form = ProfileForm(request.POST, instance=request.user)
            if form.is_valid():
                form.save()
                messages.success(request, 'Đã cập nhật thông tin cá nhân.')
                return redirect('accounts:profile')
    return render(request, 'accounts/profile.html', {
        'form': form, 'password_form': password_form,
    })


# ---------------------------------------------------------------------------
# Trang quản trị người dùng (yêu cầu quyền accounts.manage_users)
# ---------------------------------------------------------------------------
def _other_active_managers(exclude_pk):
    """Các Quản lý đang hoạt động khác (loại trừ user đang xét)."""
    return User.objects.filter(
        role=User.Role.MANAGER, is_active=True
    ).exclude(pk=exclude_pk)


def _guard_superuser_target(request, target):
    """Chặn Manager thường thao tác lên tài khoản superuser kỹ thuật.

    Chỉ superuser mới được sửa/khóa/xóa/đặt lại mật khẩu một superuser khác —
    tránh leo thang đặc quyền (Manager reset mật khẩu admin rồi chiếm Django admin).
    """
    if target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied('Không có quyền thao tác trên tài khoản superuser.')


@permission_required_ittms(MANAGE_USERS)
def user_list(request):
    """Danh sách người dùng + lọc theo vai trò, trạng thái, phòng ban, từ khóa."""
    users = User.objects.annotate(
        assigned_count=Count('assigned_tasks', distinct=True),
    ).order_by('-is_active', 'first_name', 'username')

    # Ẩn tài khoản superuser kỹ thuật khỏi Manager thường (chỉ superuser thấy).
    if not request.user.is_superuser:
        users = users.filter(is_superuser=False)

    role = request.GET.get('role', '')
    active = request.GET.get('active', '')
    department = request.GET.get('department', '').strip()
    q = request.GET.get('q', '').strip()

    if role in dict(User.Role.choices):
        users = users.filter(role=role)
    if active in ('1', '0'):
        users = users.filter(is_active=(active == '1'))
    if department:
        users = users.filter(department__icontains=department)
    if q:
        users = users.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q)
            | Q(last_name__icontains=q) | Q(email__icontains=q)
        )

    paginator = Paginator(users, 25)
    page = paginator.get_page(request.GET.get('page'))

    # Querystring giữ lại bộ lọc khi chuyển trang (bỏ tham số page)
    params = request.GET.copy()
    params.pop('page', None)
    filter_qs = params.urlencode()

    context = {
        'page_obj': page,
        'users': page.object_list,
        'filter_qs': filter_qs,
        'role_choices': User.Role.choices,
        'current': {'role': role, 'active': active, 'department': department, 'q': q},
    }
    return render(request, 'accounts/user_list.html', context)


@permission_required_ittms(MANAGE_USERS)
def user_create(request):
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Đã tạo người dùng "{user.username}".')
            return redirect('accounts:user_list')
    else:
        form = UserCreateForm()
    return render(request, 'accounts/user_form.html', {'form': form, 'mode': 'create'})


@permission_required_ittms(MANAGE_USERS)
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_superuser_target(request, target)
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=target)
        if form.is_valid():
            new_role = form.cleaned_data['role']
            new_active = form.cleaned_data.get('is_active', target.is_active)
            caps = form.cleaned_data.get('capabilities')
            cap_codes = {p.codename for p in caps} if caps else set()
            will_manage_users = new_role == User.Role.MANAGER or 'manage_users' in cap_codes

            # Chống tự khóa quyền của chính mình
            if target.pk == request.user.pk:
                if not new_active:
                    messages.error(request, 'Bạn không thể tự khóa tài khoản của mình.')
                    return redirect('accounts:user_edit', pk=pk)
                if not will_manage_users:
                    messages.error(request, 'Bạn không thể tự gỡ quyền quản lý người dùng của mình.')
                    return redirect('accounts:user_edit', pk=pk)

            # Luôn còn ít nhất 1 Quản lý đang hoạt động
            losing_manager = target.role == User.Role.MANAGER and (
                new_role != User.Role.MANAGER or not new_active
            )
            if losing_manager and not _other_active_managers(target.pk).exists():
                messages.error(request, 'Phải còn ít nhất một Quản lý đang hoạt động trong hệ thống.')
                return redirect('accounts:user_edit', pk=pk)

            form.save()
            messages.success(request, f'Đã cập nhật người dùng "{target.username}".')
            return redirect('accounts:user_list')
    else:
        form = UserEditForm(instance=target)
    return render(request, 'accounts/user_form.html', {
        'form': form, 'mode': 'edit', 'target': target, 'is_self': target.pk == request.user.pk,
    })


@permission_required_ittms(MANAGE_USERS)
def user_reset_password(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_superuser_target(request, target)
    if request.method == 'POST':
        form = SetPasswordAdminForm(request.POST, target_user=target)
        if form.is_valid():
            form.save()
            messages.success(request, f'Đã đặt lại mật khẩu cho "{target.username}".')
            return redirect('accounts:user_list')
    else:
        form = SetPasswordAdminForm(target_user=target)
    return render(request, 'accounts/user_reset_password.html', {'form': form, 'target': target})


@permission_required_ittms(MANAGE_USERS)
@require_POST
def user_toggle_active(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_superuser_target(request, target)
    if target.pk == request.user.pk:
        messages.error(request, 'Bạn không thể tự khóa/mở tài khoản của mình.')
        return redirect('accounts:user_list')
    # Đang mở mà định khóa một Quản lý → đảm bảo còn Quản lý khác
    if target.is_active and target.role == User.Role.MANAGER \
            and not _other_active_managers(target.pk).exists():
        messages.error(request, 'Phải còn ít nhất một Quản lý đang hoạt động.')
        return redirect('accounts:user_list')
    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    state = 'mở khóa' if target.is_active else 'khóa'
    messages.success(request, f'Đã {state} tài khoản "{target.username}".')
    return redirect('accounts:user_list')


@permission_required_ittms(MANAGE_USERS)
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_superuser_target(request, target)
    has_tasks = target.assigned_tasks.exists() or target.created_tasks.exists()
    if request.method == 'POST':
        if target.pk == request.user.pk:
            messages.error(request, 'Bạn không thể tự xóa tài khoản của mình.')
            return redirect('accounts:user_list')
        if target.role == User.Role.MANAGER and not _other_active_managers(target.pk).exists():
            messages.error(request, 'Phải còn ít nhất một Quản lý đang hoạt động.')
            return redirect('accounts:user_list')
        if has_tasks:
            messages.error(
                request,
                'Người dùng còn công việc liên quan — hãy khóa tài khoản thay vì xóa để giữ lịch sử.',
            )
            return redirect('accounts:user_list')
        username = target.username
        target.delete()
        messages.success(request, f'Đã xóa người dùng "{username}".')
        return redirect('accounts:user_list')
    return render(request, 'accounts/user_confirm_delete.html', {
        'target': target, 'has_tasks': has_tasks,
    })
