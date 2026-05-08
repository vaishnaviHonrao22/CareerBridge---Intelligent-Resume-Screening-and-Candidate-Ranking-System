from .models import Notification

def notifications_processor(request):
    if request.user.is_authenticated:
        # Get recent notifications (all)
        recent_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        return {
            'recent_notifications': recent_notifications,
            'unread_count': unread_count
        }
    return {
        'unread_notifications': [],
        'unread_count': 0
    }
