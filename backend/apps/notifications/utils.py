"""
Notifications utility functions
"""

def create_notification(title, message, notification_type, severity='info',
                        target_user=None, related_student_id=None, related_device_id=None):
    """Create a notification and broadcast via WebSocket"""
    from apps.notifications.models import Notification
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
    import json

    notif = Notification.objects.create(
        title=title,
        message=message,
        notification_type=notification_type,
        severity=severity,
        target_user=target_user,
        related_student_id=related_student_id,
        related_device_id=related_device_id,
    )

    # Broadcast to WebSocket
    try:
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                'notifications',
                {
                    'type': 'notification.message',
                    'data': {
                        'id': notif.id,
                        'title': notif.title,
                        'message': notif.message,
                        'notification_type': notif.notification_type,
                        'severity': notif.severity,
                        'created_at': notif.created_at.isoformat(),
                    }
                }
            )
    except Exception:
        pass  # Don't let WebSocket errors break attendance recording

    return notif

