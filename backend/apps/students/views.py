"""
Students app - Views
"""
import uuid
import csv
import io
from django.http import HttpResponse
from django.db import transaction
from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from .models import Student, Section, AcademicSession
from .serializers import (
    StudentSerializer, StudentCreateSerializer, StudentMinimalSerializer,
    SectionSerializer, AcademicSessionSerializer
)
from apps.core.models import AuditLog


class AcademicSessionListCreateView(generics.ListCreateAPIView):
    queryset = AcademicSession.objects.all()
    serializer_class = AcademicSessionSerializer


class AcademicSessionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = AcademicSession.objects.all()
    serializer_class = AcademicSessionSerializer


class SectionListCreateView(generics.ListCreateAPIView):
    queryset = Section.objects.select_related('academic_session').all()
    serializer_class = SectionSerializer
    filterset_fields = ['class_year', 'academic_session']
    search_fields = ['section_name', 'class_year']


class SectionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer


class StudentListCreateView(generics.ListCreateAPIView):
    queryset = Student.objects.select_related('section', 'section__academic_session').all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = {
        'section': ['exact'],
        'section__class_year': ['exact'],
        'status': ['exact'],
        'fingerprint_status': ['exact'],
    }
    search_fields = ['name', 'roll_number', 'email', 'section__section_name']
    ordering_fields = ['name', 'roll_number', 'created_at']
    ordering = ['section', 'roll_number']

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return StudentCreateSerializer
        return StudentSerializer

    def perform_create(self, serializer):
        student = serializer.save(created_by=self.request.user)
        AuditLog.objects.create(
            user=self.request.user, action='create',
            affected_table='students', affected_record_id=str(student.id),
            new_value={'name': student.name, 'roll_number': student.roll_number}
        )


class StudentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Student.objects.select_related('section').all()

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return StudentCreateSerializer
        return StudentSerializer

    def perform_update(self, serializer):
        old = StudentSerializer(self.get_object()).data
        student = serializer.save()
        AuditLog.objects.create(
            user=self.request.user, action='update',
            affected_table='students', affected_record_id=str(student.id),
            old_value=old, new_value=StudentSerializer(student).data
        )

    def perform_destroy(self, instance):
        AuditLog.objects.create(
            user=self.request.user, action='delete',
            affected_table='students', affected_record_id=str(instance.id),
            old_value={'name': instance.name, 'roll_number': instance.roll_number}
        )
        instance.delete()


class RegenerateQRView(APIView):
    def post(self, request, pk):
        try:
            student = Student.objects.get(pk=pk)
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)
        old_token = str(student.qr_token)
        student.qr_token = uuid.uuid4()
        student.save()
        AuditLog.objects.create(
            user=request.user, action='update',
            affected_table='students', affected_record_id=str(student.id),
            old_value={'qr_token': old_token},
            new_value={'qr_token': str(student.qr_token)}
        )
        return Response({'message': 'QR token regenerated', 'qr_token': str(student.qr_token)})


class BulkImportStudentsView(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)

        content = file.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(content))
        created, errors = [], []

        with transaction.atomic():
            for i, row in enumerate(reader, start=2):
                try:
                    section_name = row.get('section', '').strip()
                    class_year = row.get('class_year', '').strip()
                    session_name = row.get('academic_session', '').strip()

                    session = AcademicSession.objects.filter(is_active=True).first()
                    if session_name:
                        session = AcademicSession.objects.get(name=session_name)

                    section, _ = Section.objects.get_or_create(
                        section_name=section_name, class_year=class_year,
                        academic_session=session
                    )
                    student = Student.objects.create(
                        name=row['name'].strip(),
                        roll_number=row['roll_number'].strip(),
                        section=section,
                        email=row.get('email', '').strip(),
                        phone=row.get('phone', '').strip(),
                        created_by=request.user,
                    )
                    created.append(student.roll_number)
                except Exception as e:
                    errors.append({'row': i, 'error': str(e)})

        return Response({
            'created': len(created),
            'errors': errors,
            'created_roll_numbers': created,
        })


class ExportStudentsView(APIView):
    def get(self, request):
        students = Student.objects.select_related('section', 'section__academic_session').all()
        section_id = request.query_params.get('section')
        if section_id:
            students = students.filter(section_id=section_id)

        export_format = request.query_params.get('export_format', 'csv').lower()
        headers = ['Name', 'Roll Number', 'Section', 'Class Year', 'Academic Session',
                   'Email', 'Phone', 'Fingerprint ID', 'Fingerprint Status', 'Status', 'Registration Date']

        if export_format == 'xlsx':
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = 'Students'
            ws.append(headers)
            for s in students:
                ws.append([
                    s.name, s.roll_number, s.section.section_name, s.section.class_year,
                    s.section.academic_session.name, s.email, s.phone,
                    s.fingerprint_id or '', s.fingerprint_status, s.status, str(s.registration_date),
                ])
            output = io.BytesIO()
            wb.save(output)
            output.seek(0)
            response = HttpResponse(
                output.getvalue(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = 'attachment; filename="students.xlsx"'
            return response

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="students.csv"'
        writer = csv.writer(response)
        writer.writerow(headers)
        for s in students:
            writer.writerow([
                s.name, s.roll_number, s.section.section_name, s.section.class_year,
                s.section.academic_session.name, s.email, s.phone,
                s.fingerprint_id or '', s.fingerprint_status, s.status, s.registration_date,
            ])
        return response


class StudentMinimalListView(generics.ListAPIView):
    """Minimal list for dropdowns"""
    queryset = Student.objects.filter(status='active').select_related('section')
    serializer_class = StudentMinimalSerializer
    filterset_fields = ['section']
    search_fields = ['name', 'roll_number']
    pagination_class = None

