from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, AttendanceSettings, AuditLog, Holiday, StudentVerificationCode

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'role', 'is_active', 'created_at']
    list_filter = ['role', 'is_active']
    search_fields = ['username', 'email']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Role', {'fields': ('role', 'phone')}),
    )

@admin.register(AttendanceSettings)
class AttendanceSettingsAdmin(admin.ModelAdmin):
    list_display = ['in_time_cutoff', 'late_arrival_threshold', 'half_day_threshold', 'updated_at']

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['action', 'affected_table', 'affected_record_id', 'user', 'created_at']
    list_filter = ['action', 'affected_table']
    readonly_fields = ['user', 'action', 'affected_table', 'affected_record_id', 'old_value', 'new_value', 'created_at']

@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ['name', 'date', 'academic_session']

admin.site.register(StudentVerificationCode)

