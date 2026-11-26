"""
Hardware app - Views: Device management, Registration Requests, Fingerprint scan API,
Enrollment job polling (website → Pico → website)
"""
import uuid
import secrets
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from .models import Device, RegistrationRequest, EnrollmentJob
from .serializers import DeviceSerializer, RegistrationRequestSerializer, RegistrationRequestDetailSerializer, EnrollmentJobSerializer
from apps.attendance.engine import process_attendance_scan
from apps.notifications.utils import create_notification
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
import json


def authenticate_device(request):
    """Check device API key from header"""
    api_key = request.headers.get('X-Device-API-Key')
    if not api_key:
        return None
    try:
        return Device.objects.get(api_key=api_key)
    except Device.DoesNotExist:
        return None


class DeviceRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        device_identifier = request.data.get('device_identifier')
        device_name = request.data.get('device_name', 'Raspberry Pi')
        if not device_identifier:
            return Response({'error': 'device_identifier required'}, status=status.HTTP_400_BAD_REQUEST)

        device, created = Device.objects.get_or_create(
            device_identifier=device_identifier,
            defaults={
                'device_name': device_name,
                'api_key': secrets.token_hex(32),
                'location': request.data.get('location', ''),
            }
        )
        device.last_seen = timezone.now()
        device.connection_status = 'online'
        device.save()

        return Response({
            'device_id': device.id,
            'api_key': device.api_key,   # Always return — Pico needs this on reconnect
            'message': 'Device registered' if created else 'Device reconnected',
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class DeviceHeartbeatView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        device.last_seen = timezone.now()
        device.connection_status = 'online'
        device.wifi_signal = request.data.get('wifi_signal')
        device.fingerprint_sensor_status = request.data.get('sensor_status', 'ok')
        device.firmware_version = request.data.get('firmware', device.firmware_version)
        tpl_count = request.data.get('template_count')
        if tpl_count is not None:
            try:
                device.template_count = int(tpl_count)
            except (TypeError, ValueError):
                pass
        device.save()

        # Check if there is a pending enrollment or sensor test job for this device
        job = EnrollmentJob.objects.filter(
            status='pending'
        ).filter(Q(device=device) | Q(device__isnull=True)).order_by('created_at').first()
        job_data = None
        if job:
            job_data = EnrollmentJobSerializer(job).data

        return Response({
            'status': 'ok',
            'server_time': timezone.now().isoformat(),
            'pending_job': job_data
        })


class RegistrationRequestCreateView(APIView):
    """Raspberry Pi presses registration button"""
    permission_classes = [AllowAny]

    def post(self, request):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        request_id = request.data.get('request_id') or str(uuid.uuid4())

        # Idempotency
        if RegistrationRequest.objects.filter(request_id=request_id).exists():
            existing = RegistrationRequest.objects.get(request_id=request_id)
            return Response(RegistrationRequestSerializer(existing).data)

        reg_request = RegistrationRequest.objects.create(
            request_id=request_id,
            device=device,
        )

        # Notify dashboard
        create_notification(
            title='New Student Registration Request',
            message=f'Registration button pressed on {device.device_name}. Please enroll a new student.',
            notification_type='registration_request',
            severity='info',
            related_device_id=device.id,
        )

        # Broadcast attendance WebSocket
        try:
            channel_layer = get_channel_layer()
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    'notifications',
                    {
                        'type': 'notification.message',
                        'data': {
                            'type': 'registration_request',
                            'request_id': request_id,
                            'device': device.device_name,
                            'time': timezone.now().isoformat(),
                        }
                    }
                )
        except Exception:
            pass

        return Response(RegistrationRequestSerializer(reg_request).data, status=status.HTTP_201_CREATED)


class FingerprintEnrolledView(APIView):
    """Called after fingerprint is enrolled on the sensor"""
    permission_classes = [AllowAny]

    def post(self, request):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        request_id = request.data.get('request_id')
        fingerprint_id = request.data.get('fingerprint_id')
        student_id = request.data.get('student_id')

        try:
            reg_request = RegistrationRequest.objects.get(request_id=request_id, device=device)
        except RegistrationRequest.DoesNotExist:
            return Response({'error': 'Registration request not found'}, status=status.HTTP_404_NOT_FOUND)

        from apps.students.models import Student
        try:
            student = Student.objects.get(pk=student_id)
            student.fingerprint_id = fingerprint_id
            student.fingerprint_status = 'enrolled'
            student.save()
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)

        reg_request.status = 'completed'
        reg_request.student = student
        reg_request.fingerprint_slot = fingerprint_id
        reg_request.completed_at = timezone.now()
        reg_request.save()

        create_notification(
            title=f'Student Registered: {student.name}',
            message=f'{student.name} ({student.roll_number}) has been successfully enrolled with fingerprint ID {fingerprint_id}.',
            notification_type='registration_complete',
            severity='success',
            related_student_id=student.id,
        )

        return Response({'message': 'Fingerprint enrollment recorded', 'student': student.name})


class AttendanceScanView(APIView):
    """Main endpoint called by Raspberry Pi when fingerprint is scanned"""
    permission_classes = [AllowAny]

    def post(self, request):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        fingerprint_id = request.data.get('fingerprint_id')
        event_id = request.data.get('event_id')
        timestamp = request.data.get('timestamp')

        if not fingerprint_id:
            return Response(
                {'error': 'fingerprint_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Auto-generate event_id if not provided
        if not event_id:
            import time as pytime
            event_id = f"{device.device_identifier}-{fingerprint_id}-{int(pytime.time() * 1000)}"

        # If date and time given separately, combine into ISO timestamp
        if not timestamp and request.data.get('date') and request.data.get('time'):
            timestamp = f"{request.data.get('date')}T{request.data.get('time')}"

        # Parse timestamp if provided
        scan_timestamp = None
        if timestamp:
            try:
                from django.utils.dateparse import parse_datetime
                scan_timestamp = parse_datetime(timestamp)
            except Exception:
                pass

        with transaction.atomic():
            result = process_attendance_scan(
                fingerprint_id=int(fingerprint_id),
                device_id=device.device_identifier,
                event_id=event_id,
                scan_timestamp=scan_timestamp,
            )

        # Broadcast live attendance update
        if result.get('status') == 'success':
            try:
                channel_layer = get_channel_layer()
                if channel_layer:
                    async_to_sync(channel_layer.group_send)(
                        'attendance_live',
                        {
                            'type': 'attendance.update',
                            'data': {
                                'type': 'attendance_update',
                                **result,
                            }
                        }
                    )
            except Exception:
                pass

        device.last_seen = timezone.now()
        device.save(update_fields=['last_seen'])

        return Response(result)


class DeviceListView(generics.ListAPIView):
    queryset = Device.objects.all()
    serializer_class = DeviceSerializer


class DeviceDetailView(generics.RetrieveUpdateAPIView):
    queryset = Device.objects.all()
    serializer_class = DeviceSerializer


class RegistrationRequestListView(generics.ListAPIView):
    queryset = RegistrationRequest.objects.select_related('device', 'student').all()
    serializer_class = RegistrationRequestSerializer
    filterset_fields = ['status', 'device']
    ordering = ['-request_time']


class RegistrationRequestDetailView(generics.RetrieveUpdateAPIView):
    queryset = RegistrationRequest.objects.all()
    serializer_class = RegistrationRequestDetailSerializer

    def partial_update(self, request, *args, **kwargs):
        req = self.get_object()
        new_status = request.data.get('status')
        if new_status in ['rejected', 'cancelled']:
            req.status = new_status
            req.save()
            return Response(RegistrationRequestSerializer(req).data)
        return super().partial_update(request, *args, **kwargs)


# ─── Enrollment Job API ───────────────────────────────────────────────────────

class EnrollmentJobCreateView(APIView):
    """
    Teacher submits student details → creates EnrollmentJob → Pico polls and enrolls.
    POST /api/hardware/enrollment-jobs/
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        name        = request.data.get('name', '').strip()
        roll_number = request.data.get('roll_number', '').strip()
        section_id  = request.data.get('section')
        email       = request.data.get('email', '').strip()
        phone       = request.data.get('phone', '').strip()
        device_id   = request.data.get('device')
        reg_req_id  = request.data.get('registration_request_id')

        target_device = None
        if device_id:
            target_device = Device.objects.filter(pk=device_id).first()

        reg_request = None
        if reg_req_id:
            reg_request = RegistrationRequest.objects.filter(pk=reg_req_id).first()
            if reg_request and not target_device:
                target_device = reg_request.device

        # Direct sensor test from website
        if roll_number == '__TEST__':
            EnrollmentJob.objects.filter(status='pending').update(
                status='cancelled', progress_msg='Superseded by new test'
            )
            job = EnrollmentJob.objects.create(
                student_name='Sensor Test',
                roll_number='__TEST__',
                section_id=0,
                device=target_device,
                status='pending',
                progress_msg='Sensor test activated from website. Waiting for device...',
            )
            return Response(EnrollmentJobSerializer(job).data, status=status.HTTP_201_CREATED)

        if not name or not roll_number or not section_id:
            return Response({'error': 'name, roll_number and section are required'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Ensure only one active enrollment job per device at a time
        active_qs = EnrollmentJob.objects.filter(status__in=['pending', 'in_progress']).exclude(roll_number='__TEST__')
        if target_device:
            active_qs = active_qs.filter(Q(device=target_device) | Q(device__isnull=True))
        # Auto-expire stale jobs older than 3 minutes
        stale_cutoff = timezone.now() - timezone.timedelta(minutes=3)
        active_qs.filter(updated_at__lt=stale_cutoff).update(status='cancelled', progress_msg='Timed out.')
        if active_qs.filter(updated_at__gte=stale_cutoff).exists():
            return Response({'error': 'An enrollment job is already active on the device. Please wait or cancel it.'},
                            status=status.HTTP_409_CONFLICT)

        # Check duplicate roll in same section
        from apps.students.models import Student, Section
        try:
            section = Section.objects.get(pk=section_id)
        except Section.DoesNotExist:
            return Response({'error': 'Section not found'}, status=status.HTTP_400_BAD_REQUEST)

        if Student.objects.filter(roll_number=roll_number, section=section).exists():
            return Response({'error': 'Roll number already exists in this section'},
                            status=status.HTTP_400_BAD_REQUEST)

        job = EnrollmentJob.objects.create(
            student_name=name,
            roll_number=roll_number,
            section_id=section_id,
            email=email,
            phone=phone,
            device=target_device,
            registration_request=reg_request,
            status='pending',
            progress_msg='Waiting for device to pick up...',
        )
        if reg_request and reg_request.status == 'pending':
            reg_request.status = 'in_progress'
            reg_request.save(update_fields=['status', 'updated_at'])

        return Response(EnrollmentJobSerializer(job).data, status=status.HTTP_201_CREATED)


class EnrollmentJobStatusView(APIView):
    """
    Website polls this to show live enrollment progress.
    GET /api/hardware/enrollment-jobs/<id>/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            job = EnrollmentJob.objects.get(pk=pk)
        except EnrollmentJob.DoesNotExist:
            return Response({'error': 'Job not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(EnrollmentJobSerializer(job).data)

    def delete(self, request, pk):
        """Cancel a pending job."""
        try:
            job = EnrollmentJob.objects.get(pk=pk, status__in=['pending', 'in_progress'])
        except EnrollmentJob.DoesNotExist:
            return Response({'error': 'Job not found or already finished'}, status=status.HTTP_404_NOT_FOUND)
        job.status = 'cancelled'
        job.progress_msg = 'Cancelled by teacher.'
        job.save()
        return Response({'status': 'cancelled'})


class EnrollmentJobPendingView(APIView):
    """
    Pico polls this every 5 s to check for work.
    GET /api/hardware/enrollment-jobs/pending/
    Returns the oldest pending job, or 204 if none.
    Authentication: X-Device-API-Key header.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        # Grab oldest pending job assigned to this device or unassigned
        job = EnrollmentJob.objects.filter(
            status='pending'
        ).filter(Q(device=device) | Q(device__isnull=True)).order_by('created_at').first()

        if not job:
            return Response(status=status.HTTP_204_NO_CONTENT)

        job.status = 'in_progress'
        job.device = device
        job.progress_msg = 'Device received request. Place finger on sensor...'
        job.save()
        return Response(EnrollmentJobSerializer(job).data)


class EnrollmentJobUpdateView(APIView):
    """
    Pico reports enrollment progress or completion.
    POST / PATCH /api/hardware/enrollment-jobs/<id>/update/
    Authentication: X-Device-API-Key header.
    """
    permission_classes = [AllowAny]

    def post(self, request, pk):
        return self.patch(request, pk)

    def patch(self, request, pk):
        device = authenticate_device(request)
        if not device:
            return Response({'error': 'Invalid API key'}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            job = EnrollmentJob.objects.get(pk=pk)
        except EnrollmentJob.DoesNotExist:
            return Response({'error': 'Job not found'}, status=status.HTTP_404_NOT_FOUND)

        if job.device and job.device != device:
            return Response({'error': 'Device does not own this enrollment job'}, status=status.HTTP_403_FORBIDDEN)

        new_status   = request.data.get('status', job.status)
        progress_msg = request.data.get('progress_msg', job.progress_msg)
        fp_id        = request.data.get('fingerprint_id')

        job.status       = new_status
        job.progress_msg = progress_msg
        if job.device is None:
            job.device = device

        if new_status == 'success' and fp_id is not None and job.roll_number != '__TEST__':
            fp_int = int(fp_id)
            job.fingerprint_id = fp_int

            from apps.students.models import Student, Section
            with transaction.atomic():
                if Student.objects.filter(fingerprint_id=fp_int).exists():
                    job.status = 'failed'
                    job.progress_msg = f'Fingerprint ID {fp_int} already assigned to another student.'
                    job.save()
                    return Response(EnrollmentJobSerializer(job).data, status=status.HTTP_409_CONFLICT)

                try:
                    section = Section.objects.get(pk=job.section_id)
                    student = Student.objects.create(
                        name=job.student_name,
                        roll_number=job.roll_number,
                        section=section,
                        email=job.email,
                        phone=job.phone,
                        fingerprint_id=fp_int,
                        fingerprint_status='enrolled',
                    )
                    job.student = student
                    job.completed_at = timezone.now()
                    job.progress_msg = f'Enrolled! Fingerprint ID {fp_int} saved.'

                    if job.registration_request:
                        req = job.registration_request
                        req.status = 'completed'
                        req.student = student
                        req.fingerprint_slot = fp_int
                        req.completed_at = timezone.now()
                        req.save()

                    create_notification(
                        title=f'Student Enrolled: {student.name}',
                        message=f'{student.name} ({student.roll_number}) enrolled with fingerprint ID {fp_int}.',
                        notification_type='registration_complete',
                        severity='success',
                        related_student_id=student.id,
                    )
                except Exception as e:
                    job.status = 'failed'
                    job.progress_msg = f'DB error saving student: {e}'
        elif new_status in ('failed', 'cancelled'):
            job.completed_at = timezone.now()
            if job.registration_request and job.registration_request.status == 'in_progress':
                job.registration_request.status = 'failed' if new_status == 'failed' else 'cancelled'
                job.registration_request.save(update_fields=['status', 'updated_at'])

        job.save()
        return Response(EnrollmentJobSerializer(job).data)

