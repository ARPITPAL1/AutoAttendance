from django.contrib import admin
from .models import Device, RegistrationRequest

@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ['device_name', 'device_identifier', 'connection_status', 'last_seen']
    list_filter = ['connection_status']

@admin.register(RegistrationRequest)
class RegistrationRequestAdmin(admin.ModelAdmin):
    list_display = ['request_id', 'device', 'status', 'student', 'request_time']
    list_filter = ['status']

