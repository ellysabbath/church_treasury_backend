from django.core.files.base import ContentFile
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from churches.models import Church
from .models import Report
from .services import sec_breakdown, build_sec_pdf, build_sec_excel


# ============================================================
# GENERATE SEC
# ============================================================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def generate_sec(request, church_id, month):
    church = get_object_or_404(Church, pk=church_id)
    breakdown = sec_breakdown(church.id, month)

    pdf_bytes = build_sec_pdf(church, month, breakdown)
    excel_bytes = build_sec_excel(church, month, breakdown)

    report, _ = Report.objects.get_or_create(
        church=church, type="SEC_AMANA", month=month,
        defaults={"generated_by": request.user},
    )
    report.file_pdf.save(f"{church.code}-{month}-sec.pdf", ContentFile(pdf_bytes), save=False)
    report.file_excel.save(f"{church.code}-{month}-sec.xlsx", ContentFile(excel_bytes), save=False)
    report.payload = {k: str(v) for k, v in breakdown.items()}
    report.generated_by = request.user
    report.generated_at = timezone.now()
    report.save()

    return Response({
        "id": str(report.id),
        "pdf_url": report.file_pdf.url,
        "excel_url": report.file_excel.url,
        "payload": report.payload,
    })


# ============================================================
# GENERATE FINANCIAL STATEMENT
# ============================================================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def generate_statement(request, church_id, month):
    church = get_object_or_404(Church, pk=church_id)
    breakdown = sec_breakdown(church.id, month)

    pdf_bytes = build_sec_pdf(church, month, breakdown)
    excel_bytes = build_sec_excel(church, month, breakdown)

    report, _ = Report.objects.get_or_create(
        church=church, type="FINANCIAL_STATEMENT", month=month,
        defaults={"generated_by": request.user},
    )
    report.file_pdf.save(f"{church.code}-{month}-stmt.pdf", ContentFile(pdf_bytes), save=False)
    report.file_excel.save(f"{church.code}-{month}-stmt.xlsx", ContentFile(excel_bytes), save=False)
    report.payload = {k: str(v) for k, v in breakdown.items()}
    report.generated_by = request.user
    report.generated_at = timezone.now()
    report.save()

    return Response({
        "id": str(report.id),
        "pdf_url": report.file_pdf.url,
        "excel_url": report.file_excel.url,
        "payload": report.payload,
    })


# ============================================================
# LIST REPORTS
# ============================================================
class ReportList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Report.objects.all()
        church_id = request.query_params.get("church")
        month = request.query_params.get("month")
        typ = request.query_params.get("type")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if month:
            qs = qs.filter(month=month)
        if typ:
            qs = qs.filter(type=typ)
        return Response([
            {
                "id": str(r.id),
                "church": str(r.church_id) if r.church_id else None,
                "type": r.type,
                "month": r.month,
                "submitted": r.submitted,
                "submitted_at": r.submitted_at,
                "generated_at": r.generated_at,
                "pdf_url": r.file_pdf.url if r.file_pdf else None,
                "excel_url": r.file_excel.url if r.file_excel else None,
                "payload": r.payload,
            }
            for r in qs
        ])


class ReportDetail(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        r = get_object_or_404(Report, pk=pk)
        return Response({
            "id": str(r.id),
            "church": str(r.church_id) if r.church_id else None,
            "type": r.type,
            "month": r.month,
            "submitted": r.submitted,
            "submitted_at": r.submitted_at,
            "generated_at": r.generated_at,
            "pdf_url": r.file_pdf.url if r.file_pdf else None,
            "excel_url": r.file_excel.url if r.file_excel else None,
            "payload": r.payload,
        })


# ============================================================
# DOWNLOAD / SUBMIT
# ============================================================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_pdf(request, pk):
    r = get_object_or_404(Report, pk=pk)
    if not r.file_pdf:
        return Response({"detail": "Hakuna PDF."}, status=404)
    resp = HttpResponse(r.file_pdf.open("rb").read(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{r.file_pdf.name.split("/")[-1]}"'
    return resp


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_excel(request, pk):
    r = get_object_or_404(Report, pk=pk)
    if not r.file_excel:
        return Response({"detail": "Hakuna Excel."}, status=404)
    resp = HttpResponse(
        r.file_excel.open("rb").read(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="{r.file_excel.name.split("/")[-1]}"'
    return resp


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_report(request, pk):
    r = get_object_or_404(Report, pk=pk)
    r.submitted = True
    r.submitted_at = timezone.now()
    r.save()
    return Response({"detail": "Ripoti imewasilishwa.", "submitted_at": r.submitted_at})