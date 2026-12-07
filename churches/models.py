from django.db import models

# Create your models here.
import uuid
from django.db import models


class Mtaa(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)
    district = models.CharField(max_length=150)
    leader_user = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="led_mtaa"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Church(models.Model):
    STATUS = [("ACTIVE", "Hai"), ("INACTIVE", "Isiyo hai")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mtaa = models.ForeignKey(Mtaa, on_delete=models.CASCADE, related_name="churches")
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    sec_account = models.CharField(max_length=50, blank=True)
    logo_url = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="ACTIVE")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("mtaa", "code")
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Settings(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mtaa = models.OneToOneField(Mtaa, on_delete=models.CASCADE, related_name="settings")
    auto_submit_day = models.PositiveSmallIntegerField(default=10)
    close_day = models.PositiveSmallIntegerField(default=5)
    updated_at = models.DateTimeField(auto_now=True)