from django.db import models

# Create your models here.
import uuid
from django.db import models


class Report(models.Model):
    TYPES = [
        ("FINANCIAL_STATEMENT", "Financial Statement"),
        ("SEC_AMANA", "SEC Amana"),
        ("DEPARTMENT", "Department"),
        ("MTAA_COMBINED", "Mtaa Combined"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    church = models.ForeignKey("churches.Church", on_delete=models.CASCADE, null=True, blank=True, related_name="reports")
    type = models.CharField(max_length=30, choices=TYPES)
    month = models.CharField(max_length=7, db_index=True)
    generated_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)
    submitted = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    file_pdf = models.FileField(upload_to="reports/pdf/", null=True, blank=True)
    file_excel = models.FileField(upload_to="reports/excel/", null=True, blank=True)

    class Meta:
        unique_together = ("church", "type", "month")
        ordering = ["-generated_at"]