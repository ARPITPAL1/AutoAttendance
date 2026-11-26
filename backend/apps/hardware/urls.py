from django.urls import path
from .views import (
    DeviceRegisterView, DeviceHeartbeatView,
    RegistrationRequestCreateView, FingerprintEnrolledView, AttendanceScanView,
    DeviceListView, DeviceDetailView,
    RegistrationRequestListView, RegistrationRequestDetailView,
    # Enrollment job endpoints
    EnrollmentJobCreateView, EnrollmentJobStatusView,
    EnrollmentJobPendingView, EnrollmentJobUpdateView,
)

urlpatterns = [
    # ── Hardware-facing APIs (authenticated by X-Device-API-Key) ──
    path('device/register/', DeviceRegisterView.as_view(), name='device_register'),
    path('device/heartbeat/', DeviceHeartbeatView.as_view(), name='device_heartbeat'),
    path('registration-request/', RegistrationRequestCreateView.as_view(), name='reg_request'),
    path('fingerprint-enrolled/', FingerprintEnrolledView.as_view(), name='fp_enrolled'),
    path('attendance-scan/', AttendanceScanView.as_view(), name='attendance_scan'),
    # Enrollment polling (Pico polls GET, reports progress via PATCH)
    path('enrollment-jobs/pending/', EnrollmentJobPendingView.as_view(), name='enrollment_pending'),
    path('enrollment-jobs/<int:pk>/update/', EnrollmentJobUpdateView.as_view(), name='enrollment_update'),

    # ── Dashboard-facing APIs (authenticated by JWT Bearer) ──
    path('devices/', DeviceListView.as_view(), name='device_list'),
    path('devices/<int:pk>/', DeviceDetailView.as_view(), name='device_detail'),
    path('registration-requests/', RegistrationRequestListView.as_view(), name='reg_request_list'),
    path('registration-requests/<int:pk>/', RegistrationRequestDetailView.as_view(), name='reg_request_detail'),
    # Enrollment jobs (teacher creates, website polls status)
    path('enrollment-jobs/', EnrollmentJobCreateView.as_view(), name='enrollment_create'),
    path('enrollment-jobs/<int:pk>/', EnrollmentJobStatusView.as_view(), name='enrollment_status'),
]
