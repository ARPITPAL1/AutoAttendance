from django.urls import re_path
from .consumers import NotificationConsumer, AttendanceConsumer

websocket_urlpatterns = [
    re_path(r'ws/notifications/$', NotificationConsumer.as_asgi()),
    re_path(r'ws/attendance/$', AttendanceConsumer.as_asgi()),
]

