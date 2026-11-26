from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    CustomTokenObtainPairView, LogoutView, MeView,
    UserListCreateView, UserDetailView, ChangePasswordView,
    AttendanceSettingsView, HolidayListCreateView, HolidayDetailView,
    AuditLogListView, GenerateVerificationCodeView, VerifyStudentCodeView, QRLoginView,
)

urlpatterns = [
    path('login/', CustomTokenObtainPairView.as_view(), name='token_obtain'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', MeView.as_view(), name='me'),
    path('users/', UserListCreateView.as_view(), name='user_list'),
    path('users/<int:pk>/', UserDetailView.as_view(), name='user_detail'),
    path('change-password/', ChangePasswordView.as_view(), name='change_password'),
    path('settings/', AttendanceSettingsView.as_view(), name='settings'),
    path('holidays/', HolidayListCreateView.as_view(), name='holidays'),
    path('holidays/<int:pk>/', HolidayDetailView.as_view(), name='holiday_detail'),
    path('audit-logs/', AuditLogListView.as_view(), name='audit_logs'),
    path('student/generate-code/', GenerateVerificationCodeView.as_view(), name='gen_code'),
    path('student/verify-code/', VerifyStudentCodeView.as_view(), name='verify_code'),
    path('student/qr-login/', QRLoginView.as_view(), name='qr_login'),
]

