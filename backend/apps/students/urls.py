from django.urls import path
from .views import (
    StudentListCreateView, StudentDetailView, RegenerateQRView,
    BulkImportStudentsView, ExportStudentsView, StudentMinimalListView,
    SectionListCreateView, SectionDetailView,
    AcademicSessionListCreateView, AcademicSessionDetailView,
)

urlpatterns = [
    path('', StudentListCreateView.as_view(), name='student_list'),
    path('<int:pk>/', StudentDetailView.as_view(), name='student_detail'),
    path('<int:pk>/regenerate-qr/', RegenerateQRView.as_view(), name='regenerate_qr'),
    path('bulk-import/', BulkImportStudentsView.as_view(), name='bulk_import'),
    path('export/', ExportStudentsView.as_view(), name='export_students'),
    path('minimal/', StudentMinimalListView.as_view(), name='student_minimal'),
    path('sections/', SectionListCreateView.as_view(), name='section_list'),
    path('sections/<int:pk>/', SectionDetailView.as_view(), name='section_detail'),
    path('sessions/', AcademicSessionListCreateView.as_view(), name='session_list'),
    path('sessions/<int:pk>/', AcademicSessionDetailView.as_view(), name='session_detail'),
]

