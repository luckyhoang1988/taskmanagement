def notifications(request):
    """Đưa số thông báo chưa đọc ra mọi template (badge trên navbar)."""
    if not request.user.is_authenticated:
        return {}
    qs = request.user.notifications.filter(is_read=False)
    return {
        'unread_notifications_count': qs.count(),
        'recent_notifications': qs[:5],
    }
