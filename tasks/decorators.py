from functools import wraps

from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required


def manager_required(view_func):
    """Chỉ cho phép user có role Manager truy cập view."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_manager:
            raise PermissionDenied('Chỉ Quản lý mới có quyền truy cập chức năng này.')
        return view_func(request, *args, **kwargs)

    return _wrapped
