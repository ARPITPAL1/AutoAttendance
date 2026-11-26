"""
Hardware app - Serializers
"""
from rest_framework import serializers
from .models import Device, RegistrationRequest, EnrollmentJob


class DeviceSerializer(serializers.ModelSerializer):
    is_online = serializers.SerializerMethodField()
    last_seen_ago = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'device_identifier', 'location',
            'connection_status', 'fingerprint_sensor_status', 'wifi_signal',
            'last_seen', 'firmware_version', 'template_count', 'is_online', 'last_seen_ago', 'created_at'
        ]

    def get_is_online(self, obj):
        if not obj.last_seen:
            return False
        from django.utils import timezone
        from datetime import timedelta
        # Consider online if heartbeat was received within the last 180 seconds (robust against Wi-Fi scan delays)
        return (timezone.now() - obj.last_seen).total_seconds() < 180

    def get_last_seen_ago(self, obj):
        if not obj.last_seen:
            return 'Never'
        from django.utils import timezone
        diff = timezone.now() - obj.last_seen
        s = int(diff.total_seconds())
        if s < 60:
            return f'{s}s ago'
        elif s < 3600:
            return f'{s // 60}m ago'
        else:
            return f'{s // 3600}h ago'


class RegistrationRequestSerializer(serializers.ModelSerializer):
    device_name = serializers.SerializerMethodField()
    student_name = serializers.SerializerMethodField()

    class Meta:
        model = RegistrationRequest
        fields = [
            'id', 'request_id', 'device', 'device_name', 'request_time',
            'status', 'student', 'student_name', 'fingerprint_slot',
            'completed_at', 'notes', 'created_at',
        ]

    def get_device_name(self, obj):
        return obj.device.device_name

    def get_student_name(self, obj):
        return obj.student.name if obj.student else None


class RegistrationRequestDetailSerializer(RegistrationRequestSerializer):
    class Meta(RegistrationRequestSerializer.Meta):
        fields = RegistrationRequestSerializer.Meta.fields + ['notes']


class EnrollmentJobSerializer(serializers.ModelSerializer):
    student_id = serializers.SerializerMethodField()
    student_id_code = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    used_fingerprint_ids = serializers.SerializerMethodField()

    class Meta:
        model = EnrollmentJob
        fields = [
            'id', 'student_name', 'roll_number', 'section_id',
            'email', 'phone', 'status', 'progress_msg',
            'fingerprint_id', 'student_id', 'student_id_code', 'department',
            'used_fingerprint_ids', 'device_id', 'registration_request_id',
            'completed_at', 'created_at', 'updated_at',
        ]

    def get_student_id(self, obj):
        return obj.student_id

    def get_student_id_code(self, obj):
        if obj.student_id:
            return f"STU{obj.student_id:03d}"
        return ""

    def get_used_fingerprint_ids(self, obj):
        from apps.students.models import Student
        return list(
            Student.objects.filter(fingerprint_id__isnull=False)
            .values_list('fingerprint_id', flat=True)
        )

    def get_department(self, obj):
        if obj.student_id and obj.student.section:
            return obj.student.section.section_name
        if obj.section_id:
            from apps.students.models import Section
            sec = Section.objects.filter(pk=obj.section_id).first()
            if sec:
                return sec.section_name
        return ""

    def get_used_fingerprint_ids(self, obj):
        from apps.students.models import Student
        return list(
            Student.objects.filter(fingerprint_id__isnull=False)
            .values_list('fingerprint_id', flat=True)
        )

