"""
Notifications app models
"""
from django.db import models
from django.conf import settings


class Notification(models.Model):
    TYPE_CHOICES = [
        ('registration_request', 'Registration Request'),
        ('registration_complete', 'Registration Complete'),
        ('attendance_recorded', 'Attendance Recorded'),
        ('late_arrival', 'Late Arrival'),
        ('half_day', 'Half Day'),
        ('unrecognized_fingerprint', 'Unrecognized Fingerprint'),
        ('hardware_offline', 'Hardware Offline'),
        ('hardware_online', 'Hardware Online'),
        ('missing_out_time', 'Missing Out Time'),
        ('flagged_scan', 'Flagged Scan'),
        ('system', 'System'),
    ]
    SEVERITY_CHOICES = [
        ('info', 'Info'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('success', 'Success'),
    ]

    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=40, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='info')
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications'
    )
    is_read = models.BooleanField(default=False)
    related_student_id = models.IntegerField(null=True, blank=True)
    related_device_id = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.notification_type}] {self.title}"

