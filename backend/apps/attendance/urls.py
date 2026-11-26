from django.urls import path
from .views import (
    DashboardStatsView, SectionWiseStatsView,
    AttendanceListView, AttendanceTodayView, AttendanceDetailView,
    AttendanceCorrectionView, StudentAttendanceView, SectionAttendanceView,
    AttendanceTrendView, GenerateDailyAbsencesView, MyAttendanceView,
)

urlpatterns = [
    path('dashboard/', DashboardStatsView.as_view(), name='dashboard_stats'),
    path('section-stats/', SectionWiseStatsView.as_view(), name='section_stats'),
    path('', AttendanceListView.as_view(), name='attendance_list'),
    path('today/', AttendanceTodayView.as_view(), name='attendance_today'),
    path('<int:pk>/', AttendanceDetailView.as_view(), name='attendance_detail'),
    path('<int:pk>/correct/', AttendanceCorrectionView.as_view(), name='attendance_correct'),
    path('student/<int:student_id>/', StudentAttendanceView.as_view(), name='student_attendance'),
    path('section/<int:section_id>/', SectionAttendanceView.as_view(), name='section_attendance'),
    path('trend/', AttendanceTrendView.as_view(), name='attendance_trend'),
    path('generate-absences/', GenerateDailyAbsencesView.as_view(), name='generate_absences'),
    path('my/', MyAttendanceView.as_view(), name='my_attendance'),
]

