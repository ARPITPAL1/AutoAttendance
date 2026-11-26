from django.contrib import admin
from .models import Attendance, AttendanceScan

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'attendance_date', 'in_time', 'out_time', 'attendance_status', 'is_late', 'is_half_day']
    list_filter = ['attendance_status', 'is_late', 'is_half_day', 'attendance_date']
    search_fields = ['student__name', 'student__roll_number']
    date_hierarchy = 'attendance_date'

@admin.register(AttendanceScan)
class AttendanceScanAdmin(admin.ModelAdmin):
    list_display = ['student', 'scan_time', 'scan_type', 'device_id', 'processed']
    list_filter = ['scan_type', 'processed']

