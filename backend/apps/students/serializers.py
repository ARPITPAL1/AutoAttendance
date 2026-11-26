"""
Students app - Serializers
"""
import io
import qrcode
import base64
from rest_framework import serializers
from .models import Student, Section, AcademicSession


class AcademicSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicSession
        fields = '__all__'


class SectionSerializer(serializers.ModelSerializer):
    academic_session_name = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = '__all__'

    def get_academic_session_name(self, obj):
        return obj.academic_session.name

    def get_student_count(self, obj):
        return obj.students.filter(status='active').count()


class StudentSerializer(serializers.ModelSerializer):
    section_name = serializers.SerializerMethodField()
    class_year = serializers.SerializerMethodField()
    academic_session = serializers.SerializerMethodField()
    qr_code_base64 = serializers.SerializerMethodField()
    overall_attendance_percentage = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            'id', 'name', 'roll_number', 'section', 'section_name', 'class_year',
            'academic_session', 'email', 'phone', 'fingerprint_id', 'fingerprint_status',
            'qr_token', 'qr_code_base64', 'status', 'registration_date',
            'overall_attendance_percentage', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'qr_token', 'registration_date', 'created_at', 'updated_at']

    def get_section_name(self, obj):
        return obj.section.section_name

    def get_class_year(self, obj):
        return obj.section.class_year

    def get_academic_session(self, obj):
        return obj.section.academic_session.name

    def get_qr_code_base64(self, obj):
        # QR generation is handled client-side using qr_token, or on-demand
        return None

    def get_overall_attendance_percentage(self, obj):
        from apps.attendance.models import Attendance
        total = Attendance.objects.filter(student=obj).count()
        if total == 0:
            return 0.0
        present = Attendance.objects.filter(student=obj, attendance_status__in=['present', 'half_day']).count()
        return round((present / total) * 100, 2)


class StudentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = [
            'name', 'roll_number', 'section', 'email', 'phone',
            'fingerprint_id', 'fingerprint_status', 'status'
        ]

    def validate(self, attrs):
        section = attrs.get('section')
        roll_number = attrs.get('roll_number')
        if section and roll_number:
            qs = Student.objects.filter(roll_number=roll_number, section=section)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'roll_number': 'Roll number already exists in this section.'})
        return attrs


class StudentMinimalSerializer(serializers.ModelSerializer):
    """Minimal serializer for dropdowns"""
    section_name = serializers.SerializerMethodField()
    class Meta:
        model = Student
        fields = ['id', 'name', 'roll_number', 'section_name', 'status', 'qr_token']

    def get_section_name(self, obj):
        return obj.section.section_name

