from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from rest_framework.parsers import JSONParser

from .models import (
    Department, SabbathEntry, Expense, Requisition, Budget,
    BudgetTransfer, AuditLog,
)
from .serializers import (
    DepartmentSerializer, SabbathEntrySerializer, ExpenseSerializer,
    RequisitionSerializer, BudgetSerializer, BudgetTransferSerializer,
    AuditLogSerializer,
)


# ============================================================
# HELPERS
# ============================================================
def log_action(user, church, action, entity, entity_id="", before=None, after=None):
    username = getattr(user, "username", None) or "system"
    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        church=church,
        username=username,
        action=action,
        entity=entity,
        entity_id=str(entity_id),
        before=before,
        after=after,
    )


# ============================================================
# DEPARTMENTS (21 — global)
# ============================================================
class DepartmentList(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Department.objects.all().order_by("sort_order")
        return Response(DepartmentSerializer(qs, many=True).data)

    def post(self, request):
        s = DepartmentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data, status=status.HTTP_201_CREATED)


class DepartmentDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Department, pk=pk)
        return Response(DepartmentSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Department, pk=pk)
        s = DepartmentSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def patch(self, request, pk):
        obj = get_object_or_404(Department, pk=pk)
        s = DepartmentSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def delete(self, request, pk):
        obj = get_object_or_404(Department, pk=pk)
        if obj.is_auto_sadaka:
            return Response(
                {"detail": "Hauwezi kufuta idara ya 'Sadaka 50%' (auto)."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ============================================================
# SABBATH ENTRIES
# ============================================================
class EntryListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = SabbathEntry.objects.all()
        church_id = request.query_params.get("church")
        month = request.query_params.get("month")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if month:
            qs = qs.filter(month=month)
        return Response(
            SabbathEntrySerializer(qs.order_by("-date"), many=True).data
        )

    def post(self, request):
        s = SabbathEntrySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        entered_by = request.user if getattr(request.user, "is_authenticated", False) else None
        entry = s.save(entered_by=entered_by)
        log_action(request.user, entry.church, "CREATE", "entry", entry.id)
        return Response(
            SabbathEntrySerializer(entry).data,
            status=status.HTTP_201_CREATED,
        )


class EntryDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(SabbathEntry, pk=pk)
        return Response(SabbathEntrySerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(SabbathEntry, pk=pk)
        s = SabbathEntrySerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        entry = s.save()
        log_action(request.user, entry.church, "UPDATE", "entry", entry.id)
        return Response(SabbathEntrySerializer(entry).data)

    def delete(self, request, pk):
        obj = get_object_or_404(SabbathEntry, pk=pk)
        log_action(request.user, obj.church, "DELETE", "entry", obj.id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EntryApprove(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        entry = get_object_or_404(SabbathEntry, pk=pk)
        entry.approved_by = request.user if getattr(request.user, "is_authenticated", False) else None
        entry.approved_at = timezone.now()
        entry.closed = True
        entry.save()
        log_action(request.user, entry.church, "APPROVE", "entry", entry.id)
        return Response(SabbathEntrySerializer(entry).data)


class EntryReject(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        entry = get_object_or_404(SabbathEntry, pk=pk)
        entry.closed = False
        entry.approved_by = None
        entry.approved_at = None
        entry.save()
        log_action(request.user, entry.church, "REJECT", "entry", entry.id)
        return Response(SabbathEntrySerializer(entry).data)


# ============================================================
# EXPENSES
# ============================================================
class ExpenseListCreate(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]   # ← base64 ni JSON

    def get(self, request):
        qs = Expense.objects.all()
        church_id = request.query_params.get("church")
        month = request.query_params.get("month")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if month:
            qs = qs.filter(month=month)
        return Response(
            ExpenseSerializer(qs.order_by("-date"), many=True).data
        )

    def post(self, request):
        s = ExpenseSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        exp = s.save()
        log_action(request.user, exp.church, "CREATE", "expense", exp.id)
        return Response(
            ExpenseSerializer(exp).data,
            status=status.HTTP_201_CREATED,
        )


class ExpenseDetail(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def get(self, request, pk):
        obj = get_object_or_404(Expense, pk=pk)
        return Response(ExpenseSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Expense, pk=pk)
        s = ExpenseSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        exp = s.save()
        log_action(request.user, exp.church, "UPDATE", "expense", exp.id)
        return Response(ExpenseSerializer(exp).data)

    def patch(self, request, pk):
        return self.put(request, pk)

    def delete(self, request, pk):
        obj = get_object_or_404(Expense, pk=pk)
        log_action(request.user, obj.church, "DELETE", "expense", obj.id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

# ============================================================
# REQUISITIONS
# ============================================================
class RequisitionListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Requisition.objects.all()
        church_id = request.query_params.get("church")
        status_filter = request.query_params.get("status")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        return Response(
            RequisitionSerializer(qs.order_by("-created_at"), many=True).data
        )

    def post(self, request):
        s = RequisitionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = s.save()
        log_action(request.user, req.church, "CREATE", "requisition", req.id)
        return Response(
            RequisitionSerializer(req).data,
            status=status.HTTP_201_CREATED,
        )


class RequisitionDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Requisition, pk=pk)
        return Response(RequisitionSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Requisition, pk=pk)
        s = RequisitionSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        req = s.save()
        log_action(request.user, req.church, "UPDATE", "requisition", req.id)
        return Response(RequisitionSerializer(req).data)

    def delete(self, request, pk):
        obj = get_object_or_404(Requisition, pk=pk)
        log_action(request.user, obj.church, "DELETE", "requisition", obj.id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RequisitionApprove(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        r = get_object_or_404(Requisition, pk=pk)
        r.status = "IMEIDHINISHWA"
        # Kama request.user ni authenticated → tumia username; la sivyo, tumia jina kutoka request
        if getattr(request.user, "is_authenticated", False):
            r.approved_by = request.user.username
        else:
            r.approved_by = request.data.get("approved_by", "Mchungaji")
        r.approved_at = timezone.now()
        r.save()
        log_action(request.user, r.church, "APPROVE", "requisition", r.id)
        return Response(RequisitionSerializer(r).data)


class RequisitionReject(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        r = get_object_or_404(Requisition, pk=pk)
        r.status = "IMEKATAA"
        r.rejection_reason = request.data.get("reason", "")
        if getattr(request.user, "is_authenticated", False):
            r.approved_by = request.user.username
        else:
            r.approved_by = request.data.get("approved_by", "Mchungaji")
        r.approved_at = timezone.now()
        r.save()
        log_action(request.user, r.church, "REJECT", "requisition", r.id)
        return Response(RequisitionSerializer(r).data)


class RequisitionPay(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        r = get_object_or_404(Requisition, pk=pk)
        r.status = "IMELIPWA"
        r.save()
        log_action(request.user, r.church, "PAY", "requisition", r.id)
        return Response(RequisitionSerializer(r).data)

class RequisitionReject(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        r = get_object_or_404(Requisition, pk=pk)
        r.status = "IMEKATAA"
        r.rejection_reason = request.data.get("reason", "")
        r.save()
        log_action(request.user, r.church, "REJECT", "requisition", r.id)
        return Response(RequisitionSerializer(r).data)


class RequisitionPay(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        r = get_object_or_404(Requisition, pk=pk)
        r.status = "IMELIPWA"
        r.save()
        log_action(request.user, r.church, "PAY", "requisition", r.id)
        return Response(RequisitionSerializer(r).data)


# ============================================================
# BUDGETS
# ============================================================
class BudgetListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Budget.objects.all()
        church_id = request.query_params.get("church")
        year = request.query_params.get("year")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if year:
            qs = qs.filter(year=year)
        return Response(BudgetSerializer(qs.order_by("-year"), many=True).data)

    def post(self, request):
        s = BudgetSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        b = s.save()
        log_action(request.user, b.church, "CREATE", "budget", b.id)
        return Response(
            BudgetSerializer(b).data,
            status=status.HTTP_201_CREATED,
        )


class BudgetDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Budget, pk=pk)
        return Response(BudgetSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Budget, pk=pk)
        s = BudgetSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        b = s.save()
        log_action(request.user, b.church, "UPDATE", "budget", b.id)
        return Response(BudgetSerializer(b).data)

    def delete(self, request, pk):
        obj = get_object_or_404(Budget, pk=pk)
        log_action(request.user, obj.church, "DELETE", "budget", obj.id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BudgetApprove(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        b = get_object_or_404(Budget, pk=pk)
        b.status = "APPROVED"
        b.approved_by = request.user if getattr(request.user, "is_authenticated", False) else None
        b.approved_at = timezone.now()
        b.save()
        log_action(request.user, b.church, "APPROVE", "budget", b.id)
        return Response(BudgetSerializer(b).data)


# ============================================================
# BUDGET TRANSFERS
# ============================================================
class TransferListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = BudgetTransfer.objects.all()
        church_id = request.query_params.get("church")
        if church_id:
            qs = qs.filter(church_id=church_id)
        return Response(
            BudgetTransferSerializer(qs.order_by("-date"), many=True).data
        )

    def post(self, request):
        s = BudgetTransferSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        t = s.save()
        log_action(request.user, t.church, "CREATE", "transfer", t.id)
        return Response(
            BudgetTransferSerializer(t).data,
            status=status.HTTP_201_CREATED,
        )


class TransferDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(BudgetTransfer, pk=pk)
        return Response(BudgetTransferSerializer(obj).data)

    def delete(self, request, pk):
        obj = get_object_or_404(BudgetTransfer, pk=pk)
        log_action(request.user, obj.church, "DELETE", "transfer", obj.id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ============================================================
# AUDIT
# ============================================================
class AuditList(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = AuditLog.objects.all()
        church_id = request.query_params.get("church")
        action = request.query_params.get("action")
        if church_id:
            qs = qs.filter(church_id=church_id)
        if action:
            qs = qs.filter(action=action)
        return Response(AuditLogSerializer(qs[:500], many=True).data)