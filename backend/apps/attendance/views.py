"""
Attendance app - Views
"""
from datetime import date, timedelta, datetime
from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from .models import Attendance, AttendanceScan
from .serializers import (
    AttendanceSerializer, AttendanceCorrectionSerializer,
    AttendanceScanSerializer, DashboardStatsSerializer
)
from apps.students.models import Student, Section
from .engine import process_attendance_scan, generate_daily_absences


class DashboardStatsView(APIView):
    def get(self, request):
        today = timezone.localdate()
        total_students = Student.objects.filter(status='active').count()
        present = Attendance.objects.filter(
            attendance_date=today,
            attendance_status__in=['present', 'half_day']
        ).count()
        absent = Attendance.objects.filter(
            attendance_date=today, attendance_status='absent'
        ).count()
        late = Attendance.objects.filter(attendance_date=today, is_late=True).count()
        half_day = Attendance.objects.filter(attendance_date=today, is_half_day=True).count()
        pct = round((present / total_students * 100), 2) if total_students > 0 else 0.0

        return Response({
            'total_students': total_students,
            'present_today': present,
            'absent_today': absent,
            'late_arrivals': late,
            'half_day_students': half_day,
            'attendance_percentage': pct,
            'date': today,
        })


class SectionWiseStatsView(APIView):
    def get(self, request):
        today = timezone.localdate()
        date_param = request.query_params.get('date', str(today))
        try:
            query_date = datetime.strptime(date_param, '%Y-%m-%d').date()
        except ValueError:
            query_date = today

        sections = Section.objects.select_related('academic_session').all()
        result = []
        for section in sections:
            students = Student.objects.filter(section=section, status='active')
            total = students.count()
            if total == 0:
                continue
            present = Attendance.objects.filter(
                student__section=section,
                attendance_date=query_date,
                attendance_status__in=['present', 'half_day']
            ).count()
            result.append({
                'section_id': section.id,
                'section_name': section.section_name,
                'class_year': section.class_year,
                'total_students': total,
                'present': present,
                'absent': total - present,
                'percentage': round((present / total * 100), 2) if total > 0 else 0,
            })
        return Response(result)


class AttendanceListView(generics.ListAPIView):
    queryset = Attendance.objects.select_related(
        'student', 'student__section', 'corrected_by'
    ).all()
    serializer_class = AttendanceSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = {
        'attendance_date': ['exact', 'gte', 'lte'],
        'attendance_status': ['exact'],
        'is_late': ['exact'],
        'is_half_day': ['exact'],
        'student__section': ['exact'],
        'is_corrected': ['exact'],
    }
    search_fields = ['student__name', 'student__roll_number']
    ordering_fields = ['attendance_date', 'student__roll_number']
    ordering = ['-attendance_date']


class AttendanceTodayView(generics.ListAPIView):
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        today = timezone.localdate()
        return Attendance.objects.filter(attendance_date=today).select_related(
            'student', 'student__section'
        ).order_by('-created_at')


class AttendanceDetailView(generics.RetrieveAPIView):
    queryset = Attendance.objects.all()
    serializer_class = AttendanceSerializer


class AttendanceCorrectionView(generics.UpdateAPIView):
    queryset = Attendance.objects.all()
    serializer_class = AttendanceCorrectionSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class StudentAttendanceView(generics.ListAPIView):
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        student_id = self.kwargs['student_id']
        qs = Attendance.objects.filter(student_id=student_id).order_by('-attendance_date')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        student_id = self.kwargs['student_id']
        try:
            student = Student.objects.get(pk=student_id)
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)

        total = qs.count()
        present = qs.filter(attendance_status__in=['present', 'half_day']).count()
        absent = qs.filter(attendance_status='absent').count()
        late = qs.filter(is_late=True).count()
        half_day = qs.filter(is_half_day=True).count()
        return Response({
            'student_id': student.id,
            'student_name': student.name,
            'roll_number': student.roll_number,
            'section': str(student.section),
            'qr_token': str(student.qr_token),
            'summary': {
                'total_working_days': total,
                'present': present,
                'absent': absent,
                'late_arrivals': late,
                'half_days': half_day,
                'attendance_percentage': round(present / total * 100, 2) if total > 0 else 0.0,
            },
            'records': serializer.data,
        })


class SectionAttendanceView(APIView):
    def get(self, request, section_id):
        date_param = request.query_params.get('date', str(timezone.localdate()))
        try:
            query_date = datetime.strptime(date_param, '%Y-%m-%d').date()
        except ValueError:
            query_date = timezone.localdate()

        try:
            section = Section.objects.get(pk=section_id)
        except Section.DoesNotExist:
            return Response({'error': 'Section not found'}, status=status.HTTP_404_NOT_FOUND)

        students = Student.objects.filter(section=section, status='active')
        attendance_map = {
            a.student_id: a for a in
            Attendance.objects.filter(student__section=section, attendance_date=query_date)
        }

        records = []
        for student in students:
            att = attendance_map.get(student.id)
            records.append({
                'student_id': student.id,
                'name': student.name,
                'roll_number': student.roll_number,
                'in_time': att.in_time.strftime('%I:%M %p') if att and att.in_time else '--',
                'out_time': att.out_time.strftime('%I:%M %p') if att and att.out_time else '--',
                'status': att.attendance_status if att else 'absent',
                'is_late': att.is_late if att else False,
                'is_half_day': att.is_half_day if att else False,
                'remarks': att.remarks if att else '',
                'duration': att.formatted_duration() if att else '--',
            })

        total = len(records)
        present = sum(1 for r in records if r['status'] in ['present', 'half_day'])
        return Response({
            'section': SectionAttendanceDetailSerializer(section).data if hasattr(section, 'section_name') else str(section),
            'section_name': section.section_name,
            'class_year': section.class_year,
            'date': str(query_date),
            'summary': {
                'total': total,
                'present': present,
                'absent': total - present,
                'late': sum(1 for r in records if r['is_late']),
                'half_day': sum(1 for r in records if r['is_half_day']),
                'percentage': round(present / total * 100, 2) if total > 0 else 0,
            },
            'records': records,
        })


# Simple section serializer for the view above
class SectionAttendanceDetailSerializer:
    def __init__(self, section):
        self.section = section

    @property
    def data(self):
        return {
            'id': self.section.id,
            'section_name': self.section.section_name,
            'class_year': self.section.class_year,
        }


class AttendanceTrendView(APIView):
    """Daily attendance trend for charts"""
    def get(self, request):
        days = int(request.query_params.get('days', 30))
        section_id = request.query_params.get('section')
        today = timezone.localdate()
        start = today - timedelta(days=days - 1)

        result = []
        for i in range(days):
            day = start + timedelta(days=i)
            qs = Attendance.objects.filter(attendance_date=day)
            if section_id:
                qs = qs.filter(student__section_id=section_id)
            total = Student.objects.filter(status='active')
            if section_id:
                total = total.filter(section_id=section_id)
            total_count = total.count()
            present_count = qs.filter(attendance_status__in=['present', 'half_day']).count()
            result.append({
                'date': str(day),
                'present': present_count,
                'absent': total_count - present_count,
                'total': total_count,
                'percentage': round(present_count / total_count * 100, 2) if total_count > 0 else 0,
            })
        return Response(result)


class GenerateDailyAbsencesView(APIView):
    def post(self, request):
        date_param = request.data.get('date')
        if date_param:
            query_date = datetime.strptime(date_param, '%Y-%m-%d').date()
        else:
            query_date = timezone.localdate()
        result = generate_daily_absences(query_date)
        return Response(result)


class MyAttendanceView(APIView):
    """Student portal: view own attendance (allows student JWT token or direct qr_token)"""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        student_id = None
        
        # 1. From Authorization Bearer JWT
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            raw_token = auth_header.split(' ')[1]
            try:
                from rest_framework_simplejwt.tokens import AccessToken
                token_obj = AccessToken(raw_token)
                student_id = token_obj.get('student_id')
            except Exception:
                pass

        # 2. Or from qr_token query parameter
        qr_param = request.query_params.get('qr_token')
        if not student_id and qr_param:
            st = Student.objects.filter(qr_token=qr_param).first()
            if st:
                student_id = st.id

        # 3. Or direct student_id query parameter
        if not student_id:
            student_id = request.query_params.get('student_id')

        if not student_id:
            return Response({'error': 'Student identity not found in token or query.'}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            student = Student.objects.get(pk=student_id)
        except Student.DoesNotExist:
            return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)

        qs = Attendance.objects.filter(student=student).order_by('-attendance_date')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)

        from apps.students.serializers import StudentSerializer
        serializer = AttendanceSerializer(qs, many=True)
        total = qs.count()
        present = qs.filter(attendance_status__in=['present', 'half_day']).count()
        return Response({
            'student': StudentSerializer(student).data,
            'summary': {
                'total_working_days': total,
                'present': present,
                'absent': qs.filter(attendance_status='absent').count(),
                'late': qs.filter(is_late=True).count(),
                'half_days': qs.filter(is_half_day=True).count(),
                'percentage': round(present / total * 100, 2) if total > 0 else 0,
            },
            'records': serializer.data,
        })

