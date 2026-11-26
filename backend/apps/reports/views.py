"""
Reports app - PDF, Excel, CSV generation
"""
import io
import csv
from datetime import datetime
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apps.attendance.models import Attendance
from apps.students.models import Student, Section


class AttendanceReportView(APIView):
    def get(self, request):
        report_type = request.query_params.get('type', 'daily')
        section_id = request.query_params.get('section')
        student_id = request.query_params.get('student')
        date_from = request.query_params.get('date_from', str(timezone.localdate()))
        date_to = request.query_params.get('date_to', str(timezone.localdate()))
        export_format = request.query_params.get('format', 'json')

        qs = Attendance.objects.select_related('student', 'student__section').all()

        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        if section_id:
            qs = qs.filter(student__section_id=section_id)
        if student_id:
            qs = qs.filter(student_id=student_id)

        qs = qs.order_by('-attendance_date', 'student__roll_number')

        if export_format == 'csv':
            return self._export_csv(qs, report_type)
        elif export_format == 'excel':
            return self._export_excel(qs, report_type)
        elif export_format == 'pdf':
            return self._export_pdf(qs, report_type, date_from, date_to)
        else:
            # JSON summary
            total = qs.count()
            present = qs.filter(attendance_status__in=['present', 'half_day']).count()
            absent = qs.filter(attendance_status='absent').count()
            late = qs.filter(is_late=True).count()
            half_day = qs.filter(is_half_day=True).count()
            return Response({
                'report_type': report_type,
                'date_from': date_from,
                'date_to': date_to,
                'summary': {
                    'total_records': total,
                    'present': present,
                    'absent': absent,
                    'late_arrivals': late,
                    'half_days': half_day,
                    'attendance_percentage': round(present / total * 100, 2) if total > 0 else 0,
                },
                'records': [
                    {
                        'date': str(a.attendance_date),
                        'name': a.student.name,
                        'roll_number': a.student.roll_number,
                        'section': a.student.section.section_name,
                        'in_time': a.in_time.strftime('%I:%M %p') if a.in_time else '--',
                        'out_time': a.out_time.strftime('%I:%M %p') if a.out_time else '--',
                        'duration': a.formatted_duration(),
                        'status': a.attendance_status,
                        'remarks': a.remarks,
                    }
                    for a in qs[:500]
                ],
            })

    def _export_csv(self, qs, report_type):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attendance_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Date', 'Name', 'Roll Number', 'Section', 'Class Year',
                         'IN Time', 'OUT Time', 'Duration', 'Status', 'Late', 'Half Day', 'Remarks'])
        for a in qs:
            writer.writerow([
                str(a.attendance_date), a.student.name, a.student.roll_number,
                a.student.section.section_name, a.student.section.class_year,
                a.in_time.strftime('%I:%M %p') if a.in_time else '--',
                a.out_time.strftime('%I:%M %p') if a.out_time else '--',
                a.formatted_duration(), a.attendance_status,
                'Yes' if a.is_late else 'No',
                'Yes' if a.is_half_day else 'No',
                a.remarks,
            ])
        return response

    def _export_excel(self, qs, report_type):
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = 'Attendance Report'

            # Header
            headers = ['Date', 'Name', 'Roll Number', 'Section', 'Class Year',
                       'IN Time', 'OUT Time', 'Duration', 'Status', 'Late', 'Half Day', 'Remarks']
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.font = Font(bold=True, color='FFFFFF')
                cell.fill = PatternFill(start_color='1a56db', end_color='1a56db', fill_type='solid')
                cell.alignment = Alignment(horizontal='center')

            STATUS_COLORS = {
                'present': 'D1FAE5', 'absent': 'FEE2E2',
                'half_day': 'FEF3C7', 'holiday': 'E0E7FF',
            }
            for row_idx, a in enumerate(qs, 2):
                row_data = [
                    str(a.attendance_date), a.student.name, a.student.roll_number,
                    a.student.section.section_name, a.student.section.class_year,
                    a.in_time.strftime('%I:%M %p') if a.in_time else '--',
                    a.out_time.strftime('%I:%M %p') if a.out_time else '--',
                    a.formatted_duration(), a.attendance_status,
                    'Yes' if a.is_late else 'No',
                    'Yes' if a.is_half_day else 'No',
                    a.remarks,
                ]
                color = STATUS_COLORS.get(a.attendance_status, 'FFFFFF')
                for col_idx, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    cell.fill = PatternFill(start_color=color, end_color=color, fill_type='solid')

            for col in ws.columns:
                max_len = max((len(str(cell.value or '')) for cell in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 30)

            output = io.BytesIO()
            wb.save(output)
            output.seek(0)
            response = HttpResponse(
                output.getvalue(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = 'attachment; filename="attendance_report.xlsx"'
            return response
        except ImportError:
            return HttpResponse('openpyxl not installed', status=500)

    def _export_pdf(self, qs, report_type, date_from, date_to):
        try:
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib import colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
            styles = getSampleStyleSheet()
            elements = []

            elements.append(Paragraph('SOA Smart Attendance - Attendance Report', styles['Title']))
            elements.append(Paragraph(f'Period: {date_from} to {date_to}', styles['Normal']))
            elements.append(Spacer(1, 12))

            headers = ['Date', 'Name', 'Roll No', 'Section', 'IN Time', 'OUT Time', 'Duration', 'Status', 'Remarks']
            data = [headers]
            for a in qs[:200]:
                data.append([
                    str(a.attendance_date), a.student.name, a.student.roll_number,
                    a.student.section.section_name,
                    a.in_time.strftime('%I:%M %p') if a.in_time else '--',
                    a.out_time.strftime('%I:%M %p') if a.out_time else '--',
                    a.formatted_duration(), a.attendance_status, a.remarks[:30],
                ])

            table = Table(data, repeatRows=1)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a56db')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F9FAFB')]),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ]))
            elements.append(table)
            doc.build(elements)

            buffer.seek(0)
            response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = 'attachment; filename="attendance_report.pdf"'
            return response
        except ImportError:
            return HttpResponse('reportlab not installed', status=500)

