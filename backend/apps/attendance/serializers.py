"""
Attendance app - Serializers
"""
from rest_framework import serializers
from .models import Attendance, AttendanceScan
from apps.students.serializers import StudentMinimalSerializer


class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    student_roll = serializers.SerializerMethodField()
    section_name = serializers.SerializerMethodField()
    in_time_display = serializers.SerializerMethodField()
    out_time_display = serializers.SerializerMethodField()
    duration_display = serializers.SerializerMethodField()
    remarks_list = serializers.SerializerMethodField()
    corrected_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Attendance
        fields = [
            'id', 'student', 'student_name', 'student_roll', 'section_name',
            'attendance_date', 'in_time', 'out_time', 'in_time_display',
            'out_time_display', 'duration_minutes', 'duration_display',
            'attendance_status', 'is_late', 'is_half_day', 'remarks',
            'remarks_list', 'is_corrected', 'corrected_by', 'corrected_by_name',
            'correction_note', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'duration_minutes', 'created_at', 'updated_at']

    def get_student_name(self, obj):
        return obj.student.name

    def get_student_roll(self, obj):
        return obj.student.roll_number

    def get_section_name(self, obj):
        return obj.student.section.section_name

    def get_in_time_display(self, obj):
        if obj.in_time:
            from datetime import datetime, date
            dt = datetime.combine(date.today(), obj.in_time)
            return dt.strftime('%I:%M %p')
        return '--'

    def get_out_time_display(self, obj):
        if obj.out_time:
            from datetime import datetime, date
            dt = datetime.combine(date.today(), obj.out_time)
            return dt.strftime('%I:%M %p')
        return 'OUT TIME NOT RECORDED'

    def get_duration_display(self, obj):
        return obj.formatted_duration()

    def get_remarks_list(self, obj):
        return obj.get_remarks_list()

    def get_corrected_by_name(self, obj):
        return str(obj.corrected_by) if obj.corrected_by else None


class AttendanceCorrectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = ['in_time', 'out_time', 'attendance_status', 'remarks', 'correction_note']

    def update(self, instance, validated_data):
        # Recalculate duration
        from apps.core.models import AuditLog
        old_data = {
            'in_time': str(instance.in_time),
            'out_time': str(instance.out_time),
            'attendance_status': instance.attendance_status,
        }
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.calculate_duration()
        instance.is_corrected = True
        instance.corrected_by = self.context['request'].user
        instance.save()

        AuditLog.objects.create(
            user=self.context['request'].user,
            action='attendance_correct',
            affected_table='attendance',
            affected_record_id=str(instance.id),
            old_value=old_data,
            new_value=validated_data,
        )
        return instance


class AttendanceScanSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceScan
        fields = '__all__'

    def get_student_name(self, obj):
        return obj.student.name if obj.student else 'Unknown'


class DashboardStatsSerializer(serializers.Serializer):
    total_students = serializers.IntegerField()
    present_today = serializers.IntegerField()
    absent_today = serializers.IntegerField()
    late_arrivals = serializers.IntegerField()
    half_day_students = serializers.IntegerField()
    attendance_percentage = serializers.FloatField()
    date = serializers.DateField()

