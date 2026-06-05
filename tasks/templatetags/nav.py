"""Template tag hỗ trợ điều hướng: tô sáng tab navbar đang active."""
from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def nav_active(context, *url_names):
    """Trả về 'active' nếu URL hiện tại khớp một trong url_names (dạng 'namespace:name').

    Cho phép gom nhiều url_name vào một tab cha — trang con vẫn làm sáng tab cha.
    """
    request = context.get('request')
    match = getattr(request, 'resolver_match', None)
    if not match:
        return ''
    current = f'{match.namespace}:{match.url_name}' if match.namespace else match.url_name
    return 'active' if current in url_names else ''
