import io
import json

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from tasks.decorators import permission_required_ittms

from . import stats


@permission_required_ittms('tasks.view_reports')
def report_dashboard(request):
    summary = stats.overall_summary()
    productivity = stats.productivity_by_employee()
    status_dist = stats.status_distribution()
    trend = stats.completion_trend()
    context = {
        'summary': summary,
        'productivity': productivity,
        'status_labels': json.dumps([s['label'] for s in status_dist]),
        'status_values': json.dumps([s['value'] for s in status_dist]),
        'trend_labels': json.dumps([t['day'] for t in trend]),
        'trend_values': json.dumps([t['value'] for t in trend]),
    }
    return render(request, 'reports/dashboard.html', context)


@permission_required_ittms('tasks.view_reports')
def export_excel(request):
    """Xuất báo cáo năng suất ra file Excel (.xlsx)."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Năng suất'

    header = ['Nhân viên', 'Tổng việc', 'Hoàn thành', 'Quá hạn',
              'Tỉ lệ HT (%)', 'Đúng hạn (%)', 'Giờ TB']
    ws.append(header)
    purple = PatternFill(start_color='7B68EE', end_color='7B68EE', fill_type='solid')
    for col, _ in enumerate(header, start=1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = purple

    for r in stats.productivity_by_employee():
        ws.append([
            r['name'], r['total'], r['done'], r['overdue'],
            r['completion_rate'], r['on_time_rate'],
            r['avg_hours'] if r['avg_hours'] is not None else '',
        ])

    for col in ws.columns:
        width = max((len(str(c.value)) for c in col if c.value is not None), default=10)
        ws.column_dimensions[col[0].column_letter].width = width + 4

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f'bao_cao_nang_suat_{timezone.now():%Y%m%d}.xlsx'
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp


@permission_required_ittms('tasks.view_reports')
def export_pdf(request):
    """Xuất báo cáo tổng quan + năng suất ra PDF."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title='Báo cáo ITTMS')
    styles = getSampleStyleSheet()
    elements = []

    summary = stats.overall_summary()
    elements.append(Paragraph('Báo cáo năng suất — ITTMS', styles['Title']))
    elements.append(Paragraph(f'Ngày xuất: {timezone.now():%d/%m/%Y %H:%M}', styles['Normal']))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(
        f"Tổng số công việc: {summary['total']} &nbsp;|&nbsp; "
        f"Hoàn thành: {summary['done']} ({summary['completion_rate']}%) &nbsp;|&nbsp; "
        f"Đúng hạn: {summary['on_time_rate']}% &nbsp;|&nbsp; "
        f"Quá hạn: {summary['overdue']}",
        styles['Normal'],
    ))
    elements.append(Spacer(1, 16))

    data = [['Nhân viên', 'Tổng', 'Xong', 'Quá hạn', 'HT %', 'Đúng hạn %', 'Giờ TB']]
    for r in stats.productivity_by_employee():
        data.append([
            r['name'], r['total'], r['done'], r['overdue'],
            r['completion_rate'], r['on_time_rate'],
            r['avg_hours'] if r['avg_hours'] is not None else '-',
        ])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#7B68EE')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F2EFFB')]),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
    ]))
    elements.append(table)
    doc.build(elements)

    buf.seek(0)
    filename = f'bao_cao_{timezone.now():%Y%m%d}.pdf'
    resp = HttpResponse(buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp
