"""
Attendance app models
"""
from django.db import models
from django.utils import timezone
from apps.students.models import Student
from django.conf import settings


class Attendance(models.Model):
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('half_day', 'Half Day'),
        ('holiday', 'Holiday'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_records')
    attendance_date = models.DateField()
    in_time = models.TimeField(null=True, blank=True)
    out_time = models.TimeField(null=True, blank=True)
    duration_minutes = models.IntegerField(null=True, blank=True)
    attendance_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='absent')
    is_late = models.BooleanField(default=False)
    is_half_day = models.BooleanField(default=False)
    remarks = models.TextField(blank=True)
    is_corrected = models.BooleanField(default=False)
    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='corrected_attendance'
    )
    correction_note = models.TextField(blank=True)
    event_id = models.CharField(max_length=100, blank=True, db_index=True)  # Idempotency key
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'attendance'
        unique_together = ('student', 'attendance_date')
        ordering = ['-attendance_date', 'student__roll_number']
        indexes = [
            models.Index(fields=['attendance_date']),
            models.Index(fields=['student', 'attendance_date']),
        ]

    def __str__(self):
        return f"{self.student.name} - {self.attendance_date} ({self.attendance_status})"

    def calculate_duration(self):
        if self.in_time and self.out_time:
            from datetime import datetime, date
            in_dt = datetime.combine(date.today(), self.in_time)
            out_dt = datetime.combine(date.today(), self.out_time)
            diff = out_dt - in_dt
            self.duration_minutes = int(diff.total_seconds() / 60)
        return self.duration_minutes

    def get_remarks_list(self):
        return [r.strip() for r in self.remarks.split(',') if r.strip()]

    def formatted_duration(self):
        if not self.duration_minutes:
            return '--'
        hours = self.duration_minutes // 60
        minutes = self.duration_minutes % 60
        return f"{hours}h {minutes}m"


class AttendanceScan(models.Model):
    """Raw scan events from Raspberry Pi (for audit & replay)"""
    SCAN_TYPE_CHOICES = [
        ('in', 'Check In'),
        ('out', 'Check Out'),
        ('unrecognized', 'Unrecognized'),
        ('flagged', 'Flagged for Review'),
    ]
    student = models.ForeignKey(Student, on_delete=models.SET_NULL, null=True, blank=True)
    fingerprint_id = models.IntegerField(null=True, blank=True)
    device_id = models.CharField(max_length=50)
    scan_time = models.DateTimeField()
    scan_type = models.CharField(max_length=20, choices=SCAN_TYPE_CHOICES)
    event_id = models.CharField(max_length=100, unique=True)  # Idempotency
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'attendance_scans'
        ordering = ['-scan_time']

    def __str__(self):
        return f"Scan {self.event_id} - {self.scan_type} at {self.scan_time}"

