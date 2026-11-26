from django.urls import path
from .views import (
    NotificationListView, NotificationMarkReadView,
    NotificationMarkAllReadView, UnreadCountView,
)

urlpatterns = [
    path('', NotificationListView.as_view(), name='notifications'),
    path('<int:pk>/read/', NotificationMarkReadView.as_view(), name='notif_read'),
    path('mark-all-read/', NotificationMarkAllReadView.as_view(), name='notif_all_read'),
    path('unread-count/', UnreadCountView.as_view(), name='unread_count'),
]

