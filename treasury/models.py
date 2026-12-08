from django.db import models

# Create your models here.
import uuid
from django.db import models
from django.core.validators import MinValueValidator


class Department(models.Model):
    """Akaunti 21 za kanisa — global (zote zinatumika kwa makanisa yote)."""
    id = models.CharField(max_length=30, primary_key=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_auto_sadaka = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order"]

    def __str__(self):
        return self.name


class SabbathEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, related_name="entries")
    date = models.DateField()
    sabbath_number = models.PositiveSmallIntegerField()
    month = models.CharField(max_length=7, db_index=True)  # '2026-12'

    tithe = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    sadaka_total = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    camps_sec = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    camps_local = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    receipt_no = models.CharField(max_length=50, blank=True)
    entered_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, related_name="entered_entries")
    approved_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_entries")
    approved_at = models.DateTimeField(null=True, blank=True)
    closed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("church", "date", "sabbath_number")
        ordering = ["-date"]
        indexes = [
            models.Index(fields=["church", "month"]),
        ]


class EntrySpecialOffering(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(SabbathEntry, on_delete=models.CASCADE, related_name="special_offerings")
    name = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class EntryDeptIncome(models.Model):
    entry = models.ForeignKey(SabbathEntry, on_delete=models.CASCADE, related_name="dept_incomes")
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    class Meta:
        unique_together = ("entry", "department")


class Expense(models.Model):
    PAYMENT = [("BANK", "Bank"), ("CASH", "Cash")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, related_name="expenses")
    date = models.DateField()
    month = models.CharField(max_length=7, db_index=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT)

    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(0.01)])
    reason = models.TextField(blank=True)
    requested_by = models.CharField(max_length=150, blank=True, default="")
    approved_by = models.CharField(max_length=150, blank=True, default="")
    voucher_no = models.CharField(max_length=50, blank=True)
    payment_method = models.CharField(max_length=10, choices=PAYMENT, default="CASH")

    # ============================================================
    # BASE64 FILE STORAGE
    # ============================================================
    bank_name = models.CharField(max_length=100, blank=True, default="")
    bank_reference = models.CharField(max_length=100, blank=True, default="")
    deposit_date = models.DateField(null=True, blank=True)

    # Base64 strings — "data:image/jpeg;base64,/9j/4AAQ..."
    receipt_file = models.TextField(blank=True, default="")
    deposit_slip_file = models.TextField(blank=True, default="")

    # List ya {name, data (base64), type, size}
    attachment_files = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]


class Requisition(models.Model):
    STATUS = [
        ("INASUBIRI", "Inasubiri"),
        ("AMEKAGULIWA", "Amekaguliwa"),
        ("IMEIDHINISHWA", "Imeidhinishwa"),
        ("IMEKATAA", "Imekataa"),
        ("IMELIPWA", "Imelipwa"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, related_name="requisitions")
    code = models.CharField(max_length=20)
    date = models.DateField()
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    
    # ============================================================
    # MUHIMU: null=True, blank=True, default=""
    # ============================================================
    requested_by = models.CharField(max_length=150, blank=True, null=True, default="")
    approved_by = models.CharField(max_length=150, blank=True, null=True, default="")
    
    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(0.01)])
    reason = models.TextField()
    needed_by = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="INASUBIRI")
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("church", "code")
        ordering = ["-created_at"]

class RequisitionAttachment(models.Model):
    KINDS = [
        ("signed_form", "Fomu yenye sahihi"),
        ("quotations", "Nukuu 3 za bei"),
        ("invoice", "Invoice"),
        ("photo", "Picha/Barua"),
        ("board_minutes", "Dakika za Bodi"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name="attachments")
    kind = models.CharField(max_length=30, choices=KINDS)
    provided = models.BooleanField(default=False)
    file = models.FileField(upload_to="requisitions/", null=True, blank=True)
    uploaded_at = models.DateTimeField(null=True, blank=True)


class Budget(models.Model):
    STATUS = [("DRAFT", "Draft"), ("APPROVED", "Imeidhinishwa"), ("LOCKED", "Imefungwa")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, related_name="budgets")
    year = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=STATUS, default="DRAFT")
    approved_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("church", "year")
        ordering = ["-year"]


class BudgetItem(models.Model):
    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name="items")
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    class Meta:
        unique_together = ("budget", "department")


class BudgetTransfer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, related_name="transfers")
    from_dept = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="transfers_out")
    to_dept = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="transfers_in")
    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(0.01)])
    reason = models.TextField()
    approved_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.from_dept_id == self.to_dept_id:
            raise ValidationError("Hauwezi kuhamisha kwenda idara moja.")


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    church = models.ForeignKey("churches.Church", on_delete=models.SET_NULL, null=True, blank=True)
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    username = models.CharField(max_length=80)
    action = models.CharField(max_length=30)
    entity = models.CharField(max_length=50)
    entity_id = models.CharField(max_length=100, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["church", "-created_at"])]