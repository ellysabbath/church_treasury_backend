from django.db import models

# Create your models here.
import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone
from datetime import timedelta
import bcrypt


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra):
        if not username:
            raise ValueError("Username required")
        user = self.model(username=username, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra):
        extra.setdefault("role", "MCHUNGAJI")
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(username, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user — roles 4: Mchungaji, Mzee Kiongozi, Mhazini, Mkuu wa Uwakili."""

    ROLE_CHOICES = [
        ("MCHUNGAJI", "Mchungaji"),                    # Mchungaji Mkuu wa Mtaa
        ("MZEE_KIONGOZI", "Mzee Kiongozi"),            # Mzee wa kanisa
        ("MHAZINI", "Mhazini"),                        # Mweka Hazina
        ("MKUU_WA_UWAKILI", "Mkuu wa Uwakili"),        # Mkuu wa uwakili (auditor)
    ]
    STATUS_CHOICES = [
        ("ACTIVE", "Hai"),
        ("INACTIVE", "Isiyo hai"),
        ("PENDING", "Inasubiri"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mtaa = models.ForeignKey("churches.Mtaa", on_delete=models.CASCADE, related_name="users")
    church = models.ForeignKey(
        "churches.Church", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="users", help_text="Null kwa Mchungaji Mkuu/Mkuu wa Uwakili wa Mtaa"
    )

    username = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=30, choices=ROLE_CHOICES)

    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)
    address = models.TextField(blank=True)

    baptized = models.BooleanField(default=False)
    baptism_date = models.DateField(null=True, blank=True)
    profile_picture = models.TextField(blank=True)  # data URL au file path

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="ACTIVE")
    notes = models.TextField(blank=True)

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()
    USERNAME_FIELD = "username"

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["mtaa"]),
            models.Index(fields=["church"]),
            models.Index(fields=["role"]),
            models.Index(fields=["phone"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_role_display()})"

    @property
    def is_mtaa_level(self):
        return self.church_id is None


class OTPCode(models.Model):
    PURPOSE_CHOICES = [("REGISTER", "Register"), ("RESET_PASSWORD", "Reset Password")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=30, db_index=True)
    code_hash = models.CharField(max_length=255)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    user_data = models.JSONField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def set_code(self, code: str):
        self.code_hash = bcrypt.hashpw(code.encode(), bcrypt.gensalt()).decode()

    def verify(self, code: str) -> bool:
        try:
            return bcrypt.checkpw(code.encode(), self.code_hash.encode())
        except Exception:
            return False

    def is_valid(self):
        return (
            self.consumed_at is None
            and self.attempts < 5
            and timezone.now() < self.expires_at
        )

    @staticmethod
    def expiry():
        return timezone.now() + timedelta(minutes=5)


class SMSLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=30, db_index=True)
    purpose = models.CharField(max_length=30, blank=True)  # REGISTER / RESET_PASSWORD
    message = models.TextField()
    message_id = models.CharField(max_length=100, blank=True)
    ok = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["phone", "-created_at"])]