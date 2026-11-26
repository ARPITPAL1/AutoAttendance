"""
Core views: Authentication, Settings, Users, AuditLog
"""
import random
import string
from datetime import timedelta
from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User, AttendanceSettings, AuditLog, Holiday, StudentVerificationCode
from .serializers import (
    CustomTokenObtainPairSerializer, UserSerializer, UserCreateSerializer,
    AttendanceSettingsSerializer, AuditLogSerializer, HolidaySerializer,
    StudentVerificationCodeSerializer, ChangePasswordSerializer
)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class LogoutView(APIView):
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'message': 'Logged out successfully'})
        except Exception:
            return Response({'error': 'Invalid token'}, status=status.HTTP_400_BAD_REQUEST)


class MeView(APIView):
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class UserListCreateView(generics.ListCreateAPIView):
    queryset = User.objects.all().order_by('-created_at')
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return UserCreateSerializer
        return UserSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated()]


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data['old_password']):
            return Response({'error': 'Old password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(serializer.validated_data['new_password'])
        user.save()
        return Response({'message': 'Password changed successfully.'})


class AttendanceSettingsView(APIView):
    def get(self, request):
        settings = AttendanceSettings.get_settings()
        return Response(AttendanceSettingsSerializer(settings).data)

    def put(self, request):
        settings = AttendanceSettings.get_settings()
        serializer = AttendanceSettingsSerializer(settings, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        AuditLog.objects.create(
            user=request.user, action='update',
            affected_table='attendance_settings', affected_record_id='1',
            new_value=serializer.data
        )
        return Response(serializer.data)


class HolidayListCreateView(generics.ListCreateAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer


class HolidayDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer


class AuditLogListView(generics.ListAPIView):
    queryset = AuditLog.objects.all().select_related('user')
    serializer_class = AuditLogSerializer
    filterset_fields = ['action', 'affected_table', 'user']
    search_fields = ['affected_table', 'action']
    ordering_fields = ['created_at']


class GenerateVerificationCodeView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        code = ''.join(random.choices(string.digits, k=4))
        expires_at = timezone.now() + timedelta(minutes=5)
        obj = StudentVerificationCode.objects.create(code=code, expires_at=expires_at)
        return Response({
            'session_token': str(obj.session_token),
            'code': code,
            'expires_in_seconds': 300,
        })


class VerifyStudentCodeView(APIView):
    """Verify student login: session_token + code + roll_number"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        session_token = request.data.get('session_token')
        code = request.data.get('code')
        roll_number = request.data.get('roll_number')
        student_name = request.data.get('student_name')

        try:
            verification = StudentVerificationCode.objects.get(
                session_token=session_token,
                is_used=False,
            )
        except StudentVerificationCode.DoesNotExist:
            return Response({'error': 'Invalid or expired session.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check expiry
        if timezone.now() > verification.expires_at:
            return Response({'error': 'Code has expired. Please generate a new code.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check attempts
        verification.attempts += 1
        if verification.attempts > 5:
            verification.save()
            return Response({'error': 'Too many attempts. Please refresh and try again.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        if verification.code != code:
            verification.save()
            return Response({'error': 'Incorrect verification code.'}, status=status.HTTP_400_BAD_REQUEST)

        # Verify student identity
        from apps.students.models import Student
        try:
            student = Student.objects.get(roll_number=roll_number, status='active')
            if student_name and student_name.lower() not in student.name.lower():
                return Response({'error': 'Student name does not match.'}, status=status.HTTP_400_BAD_REQUEST)
        except Student.DoesNotExist:
            return Response({'error': 'Student not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Mark code as used
        verification.is_used = True
        verification.save()

        # Return student-specific JWT
        import uuid
        from rest_framework_simplejwt.tokens import AccessToken
        from rest_framework_simplejwt.tokens import RefreshToken as RF
        rf = RF()
        rf['student_id'] = student.id
        rf['student_name'] = student.name
        rf['role'] = 'student'
        rf['roll_number'] = student.roll_number
        access = rf.access_token

        return Response({
            'access': str(access),
            'refresh': str(rf),
            'student': {
                'id': student.id,
                'name': student.name,
                'roll_number': student.roll_number,
                'section': str(student.section),
            }
        })


class QRLoginView(APIView):
    """Login via QR token"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        qr_token = request.data.get('qr_token')
        if not qr_token:
            return Response({'error': 'QR token required.'}, status=status.HTTP_400_BAD_REQUEST)

        from apps.students.models import Student
        try:
            student = Student.objects.get(qr_token=qr_token, status='active')
        except Student.DoesNotExist:
            return Response({'error': 'Invalid or revoked QR code.'}, status=status.HTTP_404_NOT_FOUND)

        from rest_framework_simplejwt.tokens import RefreshToken as RF
        rf = RF()
        rf['student_id'] = student.id
        rf['student_name'] = student.name
        rf['role'] = 'student'
        rf['roll_number'] = student.roll_number
        access = rf.access_token

        return Response({
            'access': str(access),
            'refresh': str(rf),
            'student': {
                'id': student.id,
                'name': student.name,
                'roll_number': student.roll_number,
                'section': str(student.section),
                'class_year': student.section.class_year,
            }
        })

