"""
Attendance Engine - core business logic
"""
from datetime import datetime, timedelta, time
from django.utils import timezone
from apps.core.models import AttendanceSettings, Holiday
from apps.attendance.models import Attendance, AttendanceScan
from apps.students.models import Student
from apps.notifications.utils import create_notification


def get_ist_now():
    """Get current time in IST"""
    return timezone.localtime(timezone.now())


def is_working_day(date):
    """Check if a date is a working day (not holiday, not weekend per settings)"""
    settings = AttendanceSettings.get_settings()
    if date.weekday() not in settings.working_days:
        return False
    if Holiday.objects.filter(date=date).exists():
        return False
    return True


def process_attendance_scan(fingerprint_id, device_id, event_id, scan_timestamp=None):
    """
    Core attendance processing engine.
    Returns dict with result details.
    """
    # Idempotency check
    if AttendanceScan.objects.filter(event_id=event_id).exists():
        return {'status': 'duplicate', 'message': 'Event already processed'}

    settings = AttendanceSettings.get_settings()

    if scan_timestamp:
        if timezone.is_naive(scan_timestamp):
            scan_time = timezone.make_aware(scan_timestamp)
        else:
            scan_time = timezone.localtime(scan_timestamp)
    else:
        scan_time = get_ist_now()

    scan_date = scan_time.date()
    scan_time_only = scan_time.time()

    # Find student by fingerprint_id
    try:
        student = Student.objects.get(fingerprint_id=fingerprint_id, status='active')
    except Student.DoesNotExist:
        AttendanceScan.objects.create(
            fingerprint_id=fingerprint_id,
            device_id=device_id,
            scan_time=scan_time,
            scan_type='unrecognized',
            event_id=event_id,
        )
        create_notification(
            title='Unrecognized Fingerprint',
            message=f'Unrecognized fingerprint ID {fingerprint_id} from device {device_id}',
            notification_type='unrecognized_fingerprint',
            severity='warning',
        )
        return {'status': 'unrecognized', 'message': 'Fingerprint not found'}

    # Determine IN vs OUT cutoff
    in_time_cutoff = settings.in_time_cutoff   # e.g. time(12, 30)
    late_threshold = settings.late_arrival_threshold  # e.g. time(10, 30)
    half_day_threshold = settings.half_day_threshold  # e.g. time(16, 0)

    # Get or create attendance record for today
    attendance, created = Attendance.objects.get_or_create(
        student=student,
        attendance_date=scan_date,
        defaults={'attendance_status': 'absent'}
    )

    # Save raw scan
    scan = AttendanceScan.objects.create(
        student=student,
        fingerprint_id=fingerprint_id,
        device_id=device_id,
        scan_time=scan_time,
        scan_type='in',
        event_id=event_id,
    )

    result = {}

    # Decision logic
    if scan_time_only <= in_time_cutoff:
        # This is an IN scan
        if attendance.in_time is None:
            attendance.in_time = scan_time_only
            remarks = []
            if scan_time_only > late_threshold:
                attendance.is_late = True
                remarks.append('Late Comer')
            attendance.attendance_status = 'present'
            attendance.remarks = ', '.join(remarks)
            attendance.save()
            scan.scan_type = 'in'
            scan.processed = True
            scan.save()
            result = {
                'status': 'success',
                'type': 'IN',
                'student': student.name,
                'roll': student.roll_number,
                'section': str(student.section),
                'time': scan_time_only.strftime('%I:%M %p'),
                'is_late': attendance.is_late,
                'remarks': attendance.remarks,
            }
            create_notification(
                title=f'Attendance Recorded - {student.name}',
                message=f'{student.name} ({student.roll_number}) checked IN at {scan_time_only.strftime("%I:%M %p")}',
                notification_type='attendance_recorded',
                severity='success' if not attendance.is_late else 'warning',
                related_student_id=student.id,
            )
            if attendance.is_late:
                create_notification(
                    title=f'Late Arrival - {student.name}',
                    message=f'{student.name} arrived late at {scan_time_only.strftime("%I:%M %p")}',
                    notification_type='late_arrival',
                    severity='warning',
                    related_student_id=student.id,
                )
        else:
            # Already has IN, ignore duplicate IN
            result = {'status': 'already_in', 'message': 'Student already checked in'}
    else:
        # After cutoff - should be OUT
        if attendance.in_time is not None and attendance.out_time is None:
            attendance.out_time = scan_time_only
            attendance.calculate_duration()
            remarks = list(attendance.get_remarks_list())
            if scan_time_only < half_day_threshold:
                attendance.is_half_day = True
                remarks.append('Half Day')
                attendance.attendance_status = 'half_day'
            attendance.remarks = ', '.join(remarks)
            attendance.save()
            scan.scan_type = 'out'
            scan.processed = True
            scan.save()
            result = {
                'status': 'success',
                'type': 'OUT',
                'student': student.name,
                'roll': student.roll_number,
                'section': str(student.section),
                'time': scan_time_only.strftime('%I:%M %p'),
                'duration': attendance.formatted_duration(),
                'is_half_day': attendance.is_half_day,
                'remarks': attendance.remarks,
            }
            if attendance.is_half_day:
                create_notification(
                    title=f'Half Day - {student.name}',
                    message=f'{student.name} left early (Half Day) at {scan_time_only.strftime("%I:%M %p")}',
                    notification_type='half_day',
                    severity='warning',
                    related_student_id=student.id,
                )
        elif attendance.in_time is None:
            # No IN record, flag for review
            scan.scan_type = 'flagged'
            scan.processed = False
            scan.save()
            create_notification(
                title=f'Flagged Scan - {student.name}',
                message=f'{student.name} scanned after {in_time_cutoff.strftime("%I:%M %p")} without prior check-in. Flagged for review.',
                notification_type='flagged_scan',
                severity='error',
                related_student_id=student.id,
            )
            result = {'status': 'flagged', 'message': 'No IN record found, flagged for teacher review'}
        else:
            result = {'status': 'already_out', 'message': 'Student already checked out'}

    return result


def generate_daily_absences(date=None):
    """
    At end of working day, mark all students who have no attendance as Absent.
    """
    from apps.students.models import Student
    if date is None:
        date = get_ist_now().date()

    if not is_working_day(date):
        return {'skipped': True, 'reason': 'Not a working day'}

    students = Student.objects.filter(status='active')
    absent_count = 0
    for student in students:
        _, created = Attendance.objects.get_or_create(
            student=student,
            attendance_date=date,
            defaults={'attendance_status': 'absent'}
        )
        if created:
            absent_count += 1
    return {'date': str(date), 'absent_marked': absent_count}

