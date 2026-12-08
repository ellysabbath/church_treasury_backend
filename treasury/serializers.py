from rest_framework import serializers
from .models import (
    Department, SabbathEntry, EntrySpecialOffering, EntryDeptIncome,
    Expense, Requisition, RequisitionAttachment, Budget, BudgetItem,
    BudgetTransfer, AuditLog,
)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "description", "is_auto_sadaka", "sort_order"]


class SpecialOfferingSerializer(serializers.ModelSerializer):
    class Meta:
        model = EntrySpecialOffering
        fields = ["id", "name", "amount"]


class DeptIncomeSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    class Meta:
        model = EntryDeptIncome
        fields = ["department", "department_name", "amount"]


class SabbathEntrySerializer(serializers.ModelSerializer):
    special_offerings = SpecialOfferingSerializer(many=True, required=False)
    dept_incomes = DeptIncomeSerializer(many=True, required=False)
    church_name = serializers.CharField(source="church.name", read_only=True)

    class Meta:
        model = SabbathEntry
        fields = [
            "id", "church", "church_name", "date", "sabbath_number", "month",
            "tithe", "sadaka_total", "camps_sec", "camps_local",
            "receipt_no", "entered_by", "approved_by", "approved_at", "closed",
            "special_offerings", "dept_incomes", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def create(self, validated):
        specials = validated.pop("special_offerings", [])
        depts = validated.pop("dept_incomes", [])
        entry = SabbathEntry.objects.create(**validated)
        for s in specials:
            EntrySpecialOffering.objects.create(entry=entry, **s)
        for d in depts:
            EntryDeptIncome.objects.create(entry=entry, **d)
        return entry


class ExpenseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Expense
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]

    # ============================================================
    # VALIDATE BASE64
    # ============================================================
    def validate_receipt_file(self, value):
        if value and not value.startswith("data:"):
            raise serializers.ValidationError(
                "Risiti lazima iwe base64 (data:...)"
            )
        return value

    def validate_deposit_slip_file(self, value):
        if value and not value.startswith("data:"):
            raise serializers.ValidationError(
                "Bank slip lazima iwe base64 (data:...)"
            )
        return value

    def validate_attachment_files(self, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError(
                "attachment_files lazima iwe list"
            )
        for item in value:
            if not isinstance(item, dict) or "data" not in item:
                raise serializers.ValidationError(
                    "Kila attachment lazima iwe na 'data' (base64)"
                )
        return value

class RequisitionAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequisitionAttachment
        fields = ["id", "kind", "provided", "file", "uploaded_at"]


class RequisitionSerializer(serializers.ModelSerializer):
    attachments = RequisitionAttachmentSerializer(many=True, read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Requisition
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "code"]

    def create(self, validated):
        # Auto-generate code kama haipo
        if not validated.get("code"):
            church = validated.get("church")
            # Hesabu maombi yaliyopo kwa kanisa hili
            count = Requisition.objects.filter(church=church).count() + 1
            validated["code"] = f"REQ-{str(count).zfill(3)}"

        # requested_by — kama ni string, jaribu kupata User kwa username/jina
        rb = validated.get("requested_by")
        if isinstance(rb, str) and rb:
            from accounts.models import User
            user = User.objects.filter(username=rb).first() or \
                   User.objects.filter(name__icontains=rb).first()
            validated["requested_by"] = user  # inaweza kuwa None

        attachments_data = validated.pop("attachments", None)
        req = Requisition.objects.create(**validated)

        if attachments_data and isinstance(attachments_data, dict):
            for kind, provided in attachments_data.items():
                if isinstance(provided, bool):
                    RequisitionAttachment.objects.create(
                        requisition=req, kind=kind, provided=provided
                    )
        return req


class BudgetItemSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    class Meta:
        model = BudgetItem
        fields = ["department", "department_name", "amount"]


class BudgetSerializer(serializers.ModelSerializer):
    items = BudgetItemSerializer(many=True, required=False)
    class Meta:
        model = Budget
        fields = ["id", "church", "year", "status", "approved_by", "approved_at", "created_at", "items"]
        read_only_fields = ["id", "created_at"]

    def create(self, validated):
        items = validated.pop("items", [])
        budget = Budget.objects.create(**validated)
        for it in items:
            BudgetItem.objects.create(budget=budget, **it)
        return budget


class BudgetTransferSerializer(serializers.ModelSerializer):
    from_dept_name = serializers.CharField(source="from_dept.name", read_only=True)
    to_dept_name = serializers.CharField(source="to_dept.name", read_only=True)
    class Meta:
        model = BudgetTransfer
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"