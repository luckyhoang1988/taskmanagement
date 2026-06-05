from functools import wraps

from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required


def manager_required(view_func):
    """Chỉ cho phép user có role Manager truy cập view.

    Giữ lại cho tương thích; ưu tiên dùng ``permission_required_ittms`` cho các
    chức năng cần phân quyền chi tiết.
    """

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_manager:
            raise PermissionDenied('Chỉ Quản lý mới có quyền truy cập chức năng này.')
        return view_func(request, *args, **kwargs)

    return _wrapped


def permission_required_ittms(perm, message='Bạn không có quyền truy cập chức năng này.'):
    """Yêu cầu user có ``perm`` (dạng 'app_label.codename'), nếu không raise 403.

    Khác với ``permission_required`` của Django (mặc định redirect về login),
    decorator này raise ``PermissionDenied`` với thông điệp tiếng Việt, đồng nhất
    với phong cách phân quyền hiện có của dự án.
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                raise PermissionDenied(message)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
