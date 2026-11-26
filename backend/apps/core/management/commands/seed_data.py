"""
Seed database with base system configuration (users, sessions, sections, device).
No mock students or fake attendance records are created.
"""
from datetime import date
from django.core.management.base import BaseCommand
from apps.core.models import User, AttendanceSettings
from apps.students.models import AcademicSession, Section
from apps.hardware.models import Device


class Command(BaseCommand):
    help = 'Initialize base system configuration (Users, Sessions, Sections, Device)'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Clear existing data first')

    def handle(self, *args, **options):
        self.stdout.write('Initializing system configuration...')

        # Admin user
        admin, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@soa.ac.in',
                'first_name': 'Admin',
                'last_name': 'SOA',
                'role': 'admin',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        admin.set_password('admin@123')
        admin.save()

        # Teacher user
        teacher, _ = User.objects.get_or_create(
            username='teacher1',
            defaults={
                'email': 'teacher@soa.ac.in',
                'first_name': 'Priya',
                'last_name': 'Sharma',
                'role': 'teacher',
            }
        )
        teacher.set_password('teacher@123')
        teacher.save()

        # Attendance Settings
        settings, _ = AttendanceSettings.objects.get_or_create(pk=1)
        settings.working_days = [0, 1, 2, 3, 4]
        settings.in_time_cutoff = '12:30'
        settings.late_arrival_threshold = '10:30'
        settings.half_day_threshold = '16:00'
        settings.save()

        # Academic Session
        session, _ = AcademicSession.objects.get_or_create(
            name='2026-27',
            defaults={
                'start_date': date(2026, 7, 1),
                'end_date': date(2027, 5, 31),
                'is_active': True,
            }
        )

        # Base Sections
        sections_data = [
            ('CSE-A', '1st Year'), ('CSE-B', '1st Year'), ('CSE-C', '1st Year'),
            ('CSE-A', '2nd Year'), ('CSE-B', '2nd Year'),
            ('ECE-A', '1st Year'), ('ECE-B', '1st Year'),
            ('MECH-A', '1st Year'),
        ]
        for sname, cyear in sections_data:
            Section.objects.get_or_create(
                section_name=sname, class_year=cyear, academic_session=session
            )

        # Device registration
        device, _ = Device.objects.get_or_create(
            device_identifier='RPi-001',
            defaults={
                'device_name': 'Pico-W Attendance Terminal',
                'api_key': 'demo-api-key-change-in-production-rpi001',
                'location': 'Main Entrance',
                'firmware_version': 'micropython-1.0',
            }
        )
        if device.api_key != 'demo-api-key-change-in-production-rpi001':
            device.api_key = 'demo-api-key-change-in-production-rpi001'
            device.save()

        self.stdout.write(self.style.SUCCESS('Base system setup completed successfully!'))
        self.stdout.write('  Admin: admin / admin@123')
        self.stdout.write('  Teacher: teacher1 / teacher@123')
        self.stdout.write('  Device: RPi-001 (Pico-W Attendance Terminal)')
        self.stdout.write('  Students: 0 (Add actual students via website or sensor enrollment)')
