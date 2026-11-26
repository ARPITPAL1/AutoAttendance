"""
Hardware app models: Devices, Registration Requests, Fingerprint Enrollment Jobs
"""
from django.db import models
from apps.students.models import Student


class Device(models.Model):
    STATUS_CHOICES = [
        ('online', 'Online'),
        ('offline', 'Offline'),
        ('error', 'Error'),
    ]

    device_name = models.CharField(max_length=100)
    device_identifier = models.CharField(max_length=100, unique=True)
    api_key = models.CharField(max_length=64, unique=True)
    location = models.CharField(max_length=100, blank=True)
    connection_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='offline')
    fingerprint_sensor_status = models.CharField(max_length=20, default='unknown')
    wifi_signal = models.IntegerField(null=True, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    firmware_version = models.CharField(max_length=20, blank=True)
    template_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'devices'

    def __str__(self):
        return f"{self.device_name} ({self.device_identifier})"


class RegistrationRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    request_id = models.CharField(max_length=50, unique=True)
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='registration_requests')
    request_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    student = models.ForeignKey(
        Student, on_delete=models.SET_NULL, null=True, blank=True, related_name='registration_requests'
    )
    fingerprint_slot = models.IntegerField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'registration_requests'
        ordering = ['-request_time']

    def __str__(self):
        return f"Request {self.request_id} ({self.status})"


class EnrollmentJob(models.Model):
    """
    Website creates this when a teacher adds a student.
    Pico polls /api/hardware/enrollment-jobs/pending/ and processes it.
    """
    STATUS_CHOICES = [
        ('pending', 'Waiting for Pico'),
        ('in_progress', 'Pico Enrolling'),
        ('success', 'Enrolled Successfully'),
        ('failed', 'Enrollment Failed'),
        ('cancelled', 'Cancelled'),
    ]

    student_name   = models.CharField(max_length=100)
    roll_number    = models.CharField(max_length=20)
    section_id     = models.IntegerField()          # FK-less to avoid circular dep
    email          = models.EmailField(blank=True)
    phone          = models.CharField(max_length=15, blank=True)
    status         = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    progress_msg   = models.CharField(max_length=200, blank=True,
                                      default='Waiting for device...')
    fingerprint_id = models.IntegerField(null=True, blank=True)
    student        = models.ForeignKey(Student, on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name='enrollment_jobs')
    device         = models.ForeignKey(Device, on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name='enrollment_jobs')
    registration_request = models.ForeignKey(
        RegistrationRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='enrollment_jobs'
    )
    created_at     = models.DateTimeField(auto_now_add=True)
    updated_at     = models.DateTimeField(auto_now=True)
    completed_at   = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'enrollment_jobs'
        ordering = ['-created_at']

    def __str__(self):
        return f"EnrollJob {self.id} {self.student_name} ({self.status})"

