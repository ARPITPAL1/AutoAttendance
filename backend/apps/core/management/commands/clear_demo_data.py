"""
Management command: clear_demo_data
Removes ALL student, attendance, scan and enrollment data.
Preserves: users, devices, sections, academic sessions, settings.

Usage:
    python manage.py clear_demo_data
    python manage.py clear_demo_data --keep-sections   # keep sections too
"""
from django.core.management.base import BaseCommand
from apps.students.models import Student
from apps.attendance.models import Attendance, AttendanceScan
from apps.hardware.models import RegistrationRequest, EnrollmentJob


class Command(BaseCommand):
    help = 'Remove all demo/seed student and attendance data (keeps real device, users, sections)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--keep-sections', action='store_true',
            help='Preserve existing sections and academic sessions'
        )

    def handle(self, *args, **options):
        # Counts before
        sc_count  = AttendanceScan.objects.count()
        att_count = Attendance.objects.count()
        stu_count = Student.objects.count()
        rr_count  = RegistrationRequest.objects.count()
        ej_count  = EnrollmentJob.objects.count()

        AttendanceScan.objects.all().delete()
        self.stdout.write(f'  Deleted {sc_count} attendance scans')

        Attendance.objects.all().delete()
        self.stdout.write(f'  Deleted {att_count} attendance records')

        # Clear enrollment jobs before students (FK)
        EnrollmentJob.objects.all().delete()
        self.stdout.write(f'  Deleted {ej_count} enrollment jobs')

        RegistrationRequest.objects.all().delete()
        self.stdout.write(f'  Deleted {rr_count} registration requests')

        Student.objects.all().delete()
        self.stdout.write(f'  Deleted {stu_count} students')

        self.stdout.write(self.style.SUCCESS(
            '\nAll demo data removed. '
            'Students: 0 | Attendance: 0 | Scans: 0\n'
            'Add real students via the website (Add Student → fingerprint enrollment).'
        ))
