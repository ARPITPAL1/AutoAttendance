from django.contrib import admin
from .models import Student, Section, AcademicSession

@admin.register(AcademicSession)
class AcademicSessionAdmin(admin.ModelAdmin):
    list_display = ['name', 'start_date', 'end_date', 'is_active']

@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ['section_name', 'class_year', 'academic_session']
    list_filter = ['class_year', 'academic_session']

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['name', 'roll_number', 'section', 'fingerprint_status', 'status', 'created_at']
    list_filter = ['section', 'status', 'fingerprint_status']
    search_fields = ['name', 'roll_number', 'email']

