"""
Students app models
"""
import uuid
from django.db import models
from django.conf import settings


class AcademicSession(models.Model):
    name = models.CharField(max_length=20, unique=True)  # e.g. "2026-27"
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'academic_sessions'
        ordering = ['-start_date']

    def __str__(self):
        return self.name


class Section(models.Model):
    section_name = models.CharField(max_length=20)   # e.g. "CSE-A"
    class_year = models.CharField(max_length=20)     # e.g. "1st Year"
    academic_session = models.ForeignKey(
        AcademicSession, on_delete=models.CASCADE, related_name='sections'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'sections'
        unique_together = ('section_name', 'class_year', 'academic_session')
        ordering = ['class_year', 'section_name']

    def __str__(self):
        return f"{self.section_name} ({self.class_year})"


class Student(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('graduated', 'Graduated'),
    ]
    FINGERPRINT_STATUS_CHOICES = [
        ('not_enrolled', 'Not Enrolled'),
        ('enrolled', 'Enrolled'),
        ('pending', 'Pending Enrollment'),
    ]

    name = models.CharField(max_length=100)
    roll_number = models.CharField(max_length=20)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name='students')
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    fingerprint_id = models.IntegerField(null=True, blank=True, unique=True)
    fingerprint_status = models.CharField(
        max_length=20, choices=FINGERPRINT_STATUS_CHOICES, default='not_enrolled'
    )
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    registration_date = models.DateField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='registered_students'
    )

    class Meta:
        db_table = 'students'
        unique_together = ('roll_number', 'section')
        ordering = ['section', 'roll_number']

    def __str__(self):
        return f"{self.name} ({self.roll_number})"

    def get_full_section(self):
        return f"{self.section.section_name} - {self.section.class_year}"

