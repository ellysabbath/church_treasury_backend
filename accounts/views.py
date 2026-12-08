"""
accounts/views.py
-----------------
Endpoints zote za authentication, OTP, users, profile.

Features:
- Login (username + password) → JWT
- Register (request OTP → verify OTP → create user)
- Reset password (request OTP → verify OTP → reset token → set password)
- SMS via Africa's Talking
- Users list (public, for Mtaa Dashboard)
- Profile update + change password
"""

import logging
import random
import secrets
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User, OTPCode, SMSLog
from .serializers import (
    UserSerializer,
    RegisterSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    ResetPasswordSerializer,
)
from .sms import send_otp_sms, send_sms
from churches.models import Church, Mtaa

logger = logging.getLogger(__name__)


# ============================================================
# HELPERS
# ============================================================
def _json_safe(data):
    """
    Badilisha UUID na vitu vingine visivyo-JSON kuwa string.
    Hii inazuia: 'Object of type UUID is not JSON serializable'.
    """
    if isinstance(data, dict):
        return {k: _json_safe(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [_json_safe(v) for v in data]
    if isinstance(data, UUID):
        return str(data)
    if hasattr(data, "isoformat"):  # date, datetime
        return data.isoformat()
    return data


def issue_tokens(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


def log_sms(phone: str, purpose: str, message: str, result: dict) -> SMSLog:
    return SMSLog.objects.create(
        phone=phone,
        purpose=purpose,
        message=message,
        message_id=result.get("message_id") or "",
        ok=bool(result.get("ok")),
        error=result.get("error") or "",
    )


def _find_otp(phone: str, purpose: str) -> OTPCode | None:
    return (
        OTPCode.objects
        .filter(phone=phone, purpose=purpose, consumed_at__isnull=True)
        .order_by("-created_at")
        .first()
    )


# ============================================================
# LOGIN / LOGOUT / ME
# ============================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""

    if not username or not password:
        return Response(
            {"detail": "Username na password vinahitajika."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request, username=username, password=password)
    if not user:
        return Response(
            {"detail": "Jina la mtumiaji au neno la siri si sahihi."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if user.status == "INACTIVE":
        return Response(
            {"detail": "Akaunti yako imezimwa. Wasiliana na Mchungaji Mkuu."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if user.status == "PENDING":
        return Response(
            {"detail": "Akaunti yako bado haijathibitishwa. Thibitisha kwa OTP."},
            status=status.HTTP_403_FORBIDDEN,
        )

    logger.info(f"[LOGIN] {user.username} ameingia")
    return Response(issue_tokens(user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    return Response({"detail": "Umetoka kwenye mfumo."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    if request.user and request.user.is_authenticated:
        return Response(UserSerializer(request.user).data)
    return Response({"detail": "Hakuna mtumiaji aliyeingia."}, status=200)


# ============================================================
# REGISTER — OTP (SMS + DEV)
# ============================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def register_request_otp(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    data = dict(s.validated_data)  # ← dict() muhimu

    if User.objects.filter(username=data["username"]).exists():
        return Response(
            {"detail": "Username tayari lipo. Chagua lingine."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if User.objects.filter(phone=data["phone"]).exists():
        return Response(
            {"detail": "Namba hii ya simu tayari imesajiliwa."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    code = f"{random.randint(100000, 999999)}"
    otp = OTPCode(
        phone=data["phone"],
        purpose="REGISTER",
        user_data=_json_safe(data),  # ← muhimu: UUID → str
        expires_at=OTPCode.expiry(),
    )
    otp.set_code(code)
    otp.save()

    # TUMA SMS HALISI
    message = f"OTP yako ya kuthibitisha akaunti ni: {code}. Halali dakika 5."
    result = send_otp_sms(data["phone"], code, "REGISTER")
    log_sms(data["phone"], "REGISTER", message, result)

    if not result.get("ok"):
        return Response(
            {
                "detail": "Imeshindwa kutuma SMS. Jaribu tena baadaye.",
                "error": result.get("error"),
            },
            status=status.HTTP_502_BAD_GATEWAY,
        )

    response_data = {
        "detail": "OTP imetumwa kwenye simu yako.",
        "phone": data["phone"],
        "expires_in": 300,
        "sms_sent": True,
    }

    # DEV MODE — rudisha OTP kwenye response
    if settings.DEBUG:
        response_data["otp"] = code
        logger.info(f"[DEV] OTP for {data['phone']}: {code}")

    return Response(response_data)


@api_view(["POST"])
@permission_classes([AllowAny])
def register_verify_otp(request):
    s = OTPVerifySerializer(data=request.data)
    s.is_valid(raise_exception=True)
    phone = s.validated_data["phone"]
    code = s.validated_data["code"]

    otp = _find_otp(phone, "REGISTER")
    if not otp or not otp.is_valid():
        return Response(
            {"detail": "OTP si sahihi au imeisha muda. Omba OTP mpya."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not otp.verify(code):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return Response(
            {"detail": f"OTP si sahihi. Majaribio: {otp.attempts}/5"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    otp.consumed_at = timezone.now()
    otp.save(update_fields=["consumed_at"])

    data = otp.user_data or {}

    # Church lookup (UUID string)
    church_id = data.get("church")
    church = Church.objects.filter(id=church_id).first() if church_id else None

    mtaa = church.mtaa if church else Mtaa.objects.first()
    if not mtaa:
        return Response(
            {"detail": "Hakuna Mtaa kwenye mfumo. Wasiliana na admin."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    user = User(
        mtaa=mtaa,
        church=church,
        username=data["username"],
        name=data["name"],
        role=data["role"],
        email=data.get("email", ""),
        phone=data["phone"],
        address=data.get("address", ""),
        baptized=data.get("baptized", False),
        status="ACTIVE",
    )
    user.set_password(data["password"])
    user.save()

    logger.info(f"[REGISTER OK] {user.username} ({user.phone})")
    return Response(issue_tokens(user), status=status.HTTP_201_CREATED)


# ============================================================
# RESET PASSWORD — OTP (SMS + DEV)
# ============================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def request_reset_otp(request):
    s = OTPRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    phone = s.validated_data["phone"]

    if not User.objects.filter(phone=phone).exists():
        return Response(
            {"detail": "Hakuna mtumiaji mwenye namba hii."},
            status=status.HTTP_404_NOT_FOUND,
        )

    # Futa OTP za zamani
    OTPCode.objects.filter(
        phone=phone, purpose="RESET_PASSWORD", consumed_at__isnull=True
    ).update(consumed_at=timezone.now())

    code = f"{random.randint(100000, 999999)}"
    otp = OTPCode(
        phone=phone,
        purpose="RESET_PASSWORD",
        expires_at=OTPCode.expiry(),
    )
    otp.set_code(code)
    otp.save()

    # TUMA SMS HALISI
    message = f"OTP yako ya kubadilisha neno la siri ni: {code}. Halali dakika 5."
    result = send_otp_sms(phone, code, "RESET_PASSWORD")
    log_sms(phone, "RESET_PASSWORD", message, result)

    if not result.get("ok"):
        return Response(
            {
                "detail": "Imeshindwa kutuma SMS. Jaribu tena baadaye.",
                "error": result.get("error"),
            },
            status=status.HTTP_502_BAD_GATEWAY,
        )

    response_data = {
        "detail": "OTP imetumwa kwenye simu yako.",
        "phone": phone,
        "expires_in": 300,
        "sms_sent": True,
    }

    # DEV MODE
    if settings.DEBUG:
        response_data["otp"] = code
        logger.info(f"[DEV] Reset OTP for {phone}: {code}")

    return Response(response_data)


@api_view(["POST"])
@permission_classes([AllowAny])
def verify_reset_otp(request):
    phone = request.data.get("phone", "").strip()
    code = request.data.get("code", "").strip()

    if not phone or not code:
        return Response(
            {"detail": "Phone na code vinahitajika."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    otp = _find_otp(phone, "RESET_PASSWORD")
    if not otp or not otp.is_valid():
        return Response(
            {"detail": "OTP si sahihi au imeisha muda."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not otp.verify(code):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return Response(
            {"detail": f"OTP si sahihi. Majaribio: {otp.attempts}/5"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    otp.consumed_at = timezone.now()
    otp.save(update_fields=["consumed_at"])

    reset_token = secrets.token_urlsafe(32)
    cache.set(f"reset:{reset_token}", phone, timeout=600)

    return Response({
        "detail": "OTP imethibitishwa. Weka neno la siri jipya.",
        "reset_token": reset_token,
        "expires_in": 600,
    })


@api_view(["POST"])
@permission_classes([AllowAny])
def reset_password(request):
    s = ResetPasswordSerializer(data=request.data)
    s.is_valid(raise_exception=True)

    reset_token = s.validated_data["reset_token"]
    new_password = s.validated_data["new_password"]

    phone = cache.get(f"reset:{reset_token}")
    if not phone:
        return Response(
            {"detail": "Reset token si sahihi au imeisha muda. Anza upya."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = User.objects.filter(phone=phone).first()
    if not user:
        return Response(
            {"detail": "Mtumiaji haipo."},
            status=status.HTTP_404_NOT_FOUND,
        )

    user.set_password(new_password)
    user.save()
    cache.delete(f"reset:{reset_token}")

    logger.info(f"[RESET OK] {user.username}")
    return Response({"detail": "Neno la siri limebadilishwa. Unaweza kuingia."})


# ============================================================
# SMS TEST + LOGS
# ============================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def test_sms(request):
    phone = request.data.get("phone")
    if not phone:
        return Response(
            {"detail": "Weka namba ya simu."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    message = request.data.get(
        "message",
        "Hii ni SMS ya majaribio kutoka Mfumo wa Hazina ya Mtaa wa Kwembe.",
    )
    result = send_sms(phone, message)
    log_sms(phone, "TEST", message, result)
    return Response(result)


@api_view(["GET"])
@permission_classes([AllowAny])
def sms_logs(request):
    qs = SMSLog.objects.all()
    phone = request.query_params.get("phone")
    if phone:
        qs = qs.filter(phone=phone)
    limit = min(int(request.query_params.get("limit", 50)), 200)
    qs = qs[:limit]
    return Response([
        {
            "id": str(s.id),
            "phone": s.phone,
            "purpose": s.purpose,
            "message": s.message,
            "message_id": s.message_id,
            "ok": s.ok,
            "error": s.error,
            "created_at": s.created_at,
        }
        for s in qs
    ])


# ============================================================
# PROFILE / PASSWORD
# ============================================================
@api_view(["PUT"])
@permission_classes([AllowAny])
def update_profile(request):
    if not request.user or not request.user.is_authenticated:
        return Response(
            {"detail": "Unahitaji kuingia kwanza."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    user = request.user
    allowed = ["name", "email", "phone", "address", "baptized", "baptism_date", "profile_picture"]
    for k in allowed:
        if k in request.data:
            setattr(user, k, request.data[k])
    user.save()
    return Response(UserSerializer(user).data)


@api_view(["POST"])
@permission_classes([AllowAny])
def change_password(request):
    if not request.user or not request.user.is_authenticated:
        return Response(
            {"detail": "Unahitaji kuingia kwanza."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    current = request.data.get("current_password")
    new = request.data.get("new_password")

    if not current or not new:
        return Response(
            {"detail": "current_password na new_password vinahitajika."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if len(new) < 4:
        return Response(
            {"detail": "Neno la siri liwe angalau herufi 4."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not request.user.check_password(current):
        return Response(
            {"detail": "Neno la siri la sasa si sahihi."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    request.user.set_password(new)
    request.user.save()
    return Response({"detail": "Neno la siri limebadilishwa."})


# ============================================================
# USERS LIST (public — kwa MtaaDashboard)
# ============================================================
@api_view(["GET"])
@permission_classes([AllowAny])
def users_list(request):
    """
    GET /api/users/?church=<uuid>
    Public — inarudisha users wote bila auth.
    """
    qs = User.objects.all()
    church_id = request.query_params.get("church")
    if church_id:
        qs = qs.filter(church_id=church_id)
    return Response(UserSerializer(qs, many=True).data)


# ============================================================
# USER DETAIL — GET / PUT / PATCH / DELETE
# ============================================================

@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([AllowAny])
def user_detail(request, pk):
    """
    GET    /api/users/<id>/   → taarifa za mtumiaji
    PUT    /api/users/<id>/   → sasisha kwa ukamilifu
    PATCH  /api/users/<id>/   → sasisha kwa sehemu
    DELETE /api/users/<id>/   → futa (au weka INACTIVE)
    """
    user = User.objects.filter(pk=pk).first()
    if not user:
        return Response(
            {"detail": "Mtumiaji haipo."},
            status=status.HTTP_404_NOT_FOUND,
        )

    # GET
    if request.method == "GET":
        return Response(UserSerializer(user).data)

    # PUT / PATCH
    if request.method in ("PUT", "PATCH"):
        allowed = [
            "name", "email", "phone", "address",
            "baptized", "baptism_date", "profile_picture",
            "status", "notes", "role", "church", "username",
        ]

        for k in allowed:
            if k not in request.data:
                continue

            value = request.data[k]

            # ============================================================
            # CHURCH: string UUID → Church instance
            # ============================================================
            if k == "church":
                if value:
                    church_obj = Church.objects.filter(pk=value).first()
                    if not church_obj:
                        return Response(
                            {"detail": f"Kanisa lenye ID {value} halipo."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    value = church_obj
                else:
                    value = None

            setattr(user, k, value)

        # Password (kama imetumwa)
        if request.data.get("password"):
            user.set_password(request.data["password"])

        user.save()
        return Response(UserSerializer(user).data)

    # DELETE — soft delete
    if request.method == "DELETE":
        user.status = "INACTIVE"
        user.save(update_fields=["status"])
        return Response(
            {"detail": "Mtumiaji amezimwa (soft delete)."},
            status=status.HTTP_204_NO_CONTENT,
        )

    return Response(
        {"detail": "Method not allowed."},
        status=status.HTTP_405_METHOD_NOT_ALLOWED,
    )