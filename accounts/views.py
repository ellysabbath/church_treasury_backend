
"""
accounts/views.py
-----------------
Authentication, OTP, SMS, Users CRUD, Profile and Password endpoints.

Users CRUD inatumia endpoint moja:
    GET     /api/users/
    POST    /api/users/
    PUT     /api/users/
    PATCH   /api/users/
    DELETE  /api/users/

Kwa UPDATE na DELETE, tuma user ID ndani ya request body.
Kwa GET ya mtumiaji mmoja, tumia ?id=UUID.
"""

import logging
import random
import secrets
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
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
    AdminCreateUserSerializer,
)
from .sms import send_otp_sms, send_sms

from churches.models import Church, Mtaa


logger = logging.getLogger(__name__)


# ============================================================
# HELPERS
# ============================================================

def _json_safe(data):
    """
    Convert UUID, date and datetime objects into JSON-safe values.
    """

    if isinstance(data, dict):
        return {
            key: _json_safe(value)
            for key, value in data.items()
        }

    if isinstance(data, (list, tuple)):
        return [
            _json_safe(value)
            for value in data
        ]

    if isinstance(data, UUID):
        return str(data)

    if hasattr(data, "isoformat"):
        return data.isoformat()

    return data


def issue_tokens(user):
    """
    Generate JWT access and refresh tokens.
    """

    refresh = RefreshToken.for_user(user)

    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


def log_sms(phone, purpose, message, result):
    """
    Save SMS delivery information.
    """

    result = result or {}

    return SMSLog.objects.create(
        phone=phone,
        purpose=purpose,
        message=message,
        message_id=result.get("message_id") or "",
        ok=bool(result.get("ok")),
        error=result.get("error") or "",
    )


def _find_otp(phone, purpose):
    """
    Find the latest unused OTP.
    """

    return (
        OTPCode.objects
        .filter(
            phone=phone,
            purpose=purpose,
            consumed_at__isnull=True,
        )
        .order_by("-created_at")
        .first()
    )


def _get_user_in_current_mtaa(user_id, current_user):
    """
    Get a user belonging to the logged-in user's Mtaa.

    Returns None when the ID is invalid or the user does not
    belong to the current Mtaa.
    """

    try:
        return get_object_or_404(
            User,
            pk=user_id,
            mtaa_id=current_user.mtaa_id,
        )
    except (ValidationError, ValueError, TypeError):
        return None


def _error(message, http_status=status.HTTP_400_BAD_REQUEST, **extra):
    """
    Standard JSON error response.
    """

    data = {
        "success": False,
        "message": message,
    }

    data.update(extra)

    return Response(data, status=http_status)


# ============================================================
# LOGIN
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):

    username = (
        request.data.get("username") or ""
    ).strip()

    password = request.data.get("password") or ""

    if not username or not password:
        return Response(
            {
                "detail": "Username na password vinahitajika."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(
        request,
        username=username,
        password=password,
    )

    if not user:
        return Response(
            {
                "detail": "Jina la mtumiaji au neno la siri si sahihi."
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if user.status == "INACTIVE":
        return Response(
            {
                "detail": "Akaunti yako imezimwa. Wasiliana na Mchungaji Mkuu."
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if user.status == "PENDING":
        return Response(
            {
                "detail": "Akaunti yako bado haijathibitishwa. Thibitisha kwa OTP."
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if not user.is_active:
        return Response(
            {
                "detail": "Akaunti yako haijawezeshwa."
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    logger.info("[LOGIN] %s ameingia", user.username)

    return Response(
        issue_tokens(user),
        status=status.HTTP_200_OK,
    )


# ============================================================
# LOGOUT
# ============================================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):

    return Response(
        {
            "detail": "Umetoka kwenye mfumo."
        },
        status=status.HTTP_200_OK,
    )


# ============================================================
# CURRENT USER PROFILE
# ============================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):

    return Response(
        UserSerializer(request.user).data,
        status=status.HTTP_200_OK,
    )


# ============================================================
# REGISTER - REQUEST OTP
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def register_request_otp(request):

    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    data = dict(serializer.validated_data)

    if User.objects.filter(
        username__iexact=data["username"]
    ).exists():

        return Response(
            {
                "detail": "Username tayari lipo. Chagua lingine."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if User.objects.filter(
        phone=data["phone"]
    ).exists():

        return Response(
            {
                "detail": "Namba hii ya simu tayari imesajiliwa."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    code = f"{random.randint(100000, 999999)}"

    otp = OTPCode(
        phone=data["phone"],
        purpose="REGISTER",
        user_data=_json_safe(data),
        expires_at=OTPCode.expiry(),
    )

    otp.set_code(code)
    otp.save()

    message = (
        f"OTP yako ya kuthibitisha akaunti ni: {code}. "
        "Halali dakika 5."
    )

    result = send_otp_sms(
        data["phone"],
        code,
        "REGISTER",
    )

    log_sms(
        data["phone"],
        "REGISTER",
        message,
        result,
    )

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

    if settings.DEBUG:
        response_data["otp"] = code

        logger.info(
            "[DEV] OTP for %s: %s",
            data["phone"],
            code,
        )

    return Response(
        response_data,
        status=status.HTTP_200_OK,
    )


# ============================================================
# REGISTER - VERIFY OTP
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def register_verify_otp(request):

    serializer = OTPVerifySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    phone = serializer.validated_data["phone"]
    code = serializer.validated_data["code"]

    otp = _find_otp(phone, "REGISTER")

    if not otp or not otp.is_valid():

        return Response(
            {
                "detail": "OTP si sahihi au muda wake umeisha. Omba OTP mpya."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not otp.verify(code):

        otp.attempts += 1
        otp.save(update_fields=["attempts"])

        return Response(
            {
                "detail": f"OTP si sahihi. Majaribio: {otp.attempts}/5"
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = otp.user_data or {}

    church_id = data.get("church")

    church = None

    if church_id:
        church = Church.objects.filter(
            id=church_id
        ).first()

    if church:
        mtaa = church.mtaa
    else:
        mtaa = Mtaa.objects.first()

    if not mtaa:

        return Response(
            {
                "detail": "Hakuna Mtaa kwenye mfumo. Wasiliana na admin."
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    try:
        with transaction.atomic():

            if User.objects.filter(
                username__iexact=data["username"]
            ).exists():

                return Response(
                    {
                        "detail": "Username tayari imesajiliwa."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if User.objects.filter(
                phone=phone
            ).exists():

                return Response(
                    {
                        "detail": "Namba hii ya simu tayari imesajiliwa."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user = User(
                mtaa=mtaa,
                church=church,
                username=data["username"],
                name=data["name"],
                role=data["role"],
                email=data.get("email", ""),
                phone=phone,
                address=data.get("address", ""),
                baptized=data.get("baptized", False),
                status="ACTIVE",
            )

            user.set_password(data["password"])
            user.save()

            otp.consumed_at = timezone.now()
            otp.save(update_fields=["consumed_at"])

    except IntegrityError:

        return Response(
            {
                "detail": "Taarifa hizi tayari zimesajiliwa."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    logger.info(
        "[REGISTER OK] %s (%s)",
        user.username,
        user.phone,
    )

    return Response(
        issue_tokens(user),
        status=status.HTTP_201_CREATED,
    )


# ============================================================
# RESET PASSWORD - REQUEST OTP
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def request_reset_otp(request):

    serializer = OTPRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    phone = serializer.validated_data["phone"]

    if not User.objects.filter(phone=phone).exists():

        return Response(
            {
                "detail": "Hakuna mtumiaji mwenye namba hii."
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    OTPCode.objects.filter(
        phone=phone,
        purpose="RESET_PASSWORD",
        consumed_at__isnull=True,
    ).update(
        consumed_at=timezone.now()
    )

    code = f"{random.randint(100000, 999999)}"

    otp = OTPCode(
        phone=phone,
        purpose="RESET_PASSWORD",
        expires_at=OTPCode.expiry(),
    )

    otp.set_code(code)
    otp.save()

    message = (
        f"OTP yako ya kubadilisha neno la siri ni: {code}. "
        "Halali dakika 5."
    )

    result = send_otp_sms(
        phone,
        code,
        "RESET_PASSWORD",
    )

    log_sms(
        phone,
        "RESET_PASSWORD",
        message,
        result,
    )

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

    if settings.DEBUG:
        response_data["otp"] = code

        logger.info(
            "[DEV] Reset OTP for %s: %s",
            phone,
            code,
        )

    return Response(
        response_data,
        status=status.HTTP_200_OK,
    )


# ============================================================
# RESET PASSWORD - VERIFY OTP
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def verify_reset_otp(request):

    phone = (
        request.data.get("phone") or ""
    ).strip()

    code = (
        request.data.get("code") or ""
    ).strip()

    if not phone or not code:

        return Response(
            {
                "detail": "Phone na code vinahitajika."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    otp = _find_otp(
        phone,
        "RESET_PASSWORD",
    )

    if not otp or not otp.is_valid():

        return Response(
            {
                "detail": "OTP si sahihi au muda wake umeisha."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not otp.verify(code):

        otp.attempts += 1
        otp.save(update_fields=["attempts"])

        return Response(
            {
                "detail": f"OTP si sahihi. Majaribio: {otp.attempts}/5"
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    otp.consumed_at = timezone.now()
    otp.save(update_fields=["consumed_at"])

    reset_token = secrets.token_urlsafe(32)

    cache.set(
        f"reset:{reset_token}",
        phone,
        timeout=600,
    )

    return Response(
        {
            "detail": "OTP imethibitishwa. Weka neno la siri jipya.",
            "reset_token": reset_token,
            "expires_in": 600,
        },
        status=status.HTTP_200_OK,
    )


# ============================================================
# RESET PASSWORD - SET NEW PASSWORD
# ============================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def reset_password(request):

    serializer = ResetPasswordSerializer(
        data=request.data
    )

    serializer.is_valid(raise_exception=True)

    reset_token = serializer.validated_data["reset_token"]
    new_password = serializer.validated_data["new_password"]

    phone = cache.get(
        f"reset:{reset_token}"
    )

    if not phone:

        return Response(
            {
                "detail": "Reset token si sahihi au umeisha muda. Anza upya."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = User.objects.filter(
        phone=phone
    ).first()

    if not user:

        return Response(
            {
                "detail": "Mtumiaji hayupo."
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    user.set_password(new_password)
    user.save(update_fields=["password"])

    cache.delete(
        f"reset:{reset_token}"
    )

    logger.info(
        "[RESET OK] %s",
        user.username,
    )

    return Response(
        {
            "detail": "Neno la siri limebadilishwa. Unaweza kuingia."
        },
        status=status.HTTP_200_OK,
    )


# ============================================================
# SMS TEST
# ============================================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def test_sms(request):

    phone = request.data.get("phone")

    if not phone:

        return Response(
            {
                "detail": "Weka namba ya simu."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    message = request.data.get(
        "message",
        "Hii ni SMS ya majaribio kutoka Mfumo wa Hazina ya Mtaa.",
    )

    result = send_sms(
        phone,
        message,
    )

    log_sms(
        phone,
        "TEST",
        message,
        result,
    )

    return Response(
        result,
        status=(
            status.HTTP_200_OK
            if result.get("ok")
            else status.HTTP_502_BAD_GATEWAY
        ),
    )


# ============================================================
# SMS LOGS
# ============================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def sms_logs(request):

    qs = SMSLog.objects.all()

    phone = request.query_params.get("phone")

    if phone:
        qs = qs.filter(phone=phone)

    try:
        limit = int(
            request.query_params.get("limit", 50)
        )
    except (ValueError, TypeError):
        limit = 50

    limit = max(1, min(limit, 200))

    qs = qs.order_by("-created_at")[:limit]

    data = [
        {
            "id": str(item.id),
            "phone": item.phone,
            "purpose": item.purpose,
            "message": item.message,
            "message_id": item.message_id,
            "ok": item.ok,
            "error": item.error,
            "created_at": item.created_at,
        }
        for item in qs
    ]

    return Response(
        data,
        status=status.HTTP_200_OK,
    )


# ============================================================
# UPDATE PROFILE
# ============================================================

@api_view(["PUT", "PATCH"])
@permission_classes([IsAuthenticated])
def update_profile(request):

    user = request.user

    allowed_fields = [
        "name",
        "email",
        "phone",
        "address",
        "baptized",
        "baptism_date",
        "profile_picture",
    ]

    for field in allowed_fields:

        if field in request.data:
            setattr(
                user,
                field,
                request.data[field],
            )

    user.save()

    return Response(
        UserSerializer(user).data,
        status=status.HTTP_200_OK,
    )


# ============================================================
# CHANGE OWN PASSWORD
# ============================================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):

    current_password = request.data.get("current_password")
    new_password = request.data.get("new_password")

    if not current_password or not new_password:

        return Response(
            {
                "detail": "current_password na new_password vinahitajika."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if len(new_password) < 4:

        return Response(
            {
                "detail": "Neno la siri liwe angalau herufi 4."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not request.user.check_password(current_password):

        return Response(
            {
                "detail": "Neno la siri la sasa si sahihi."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    request.user.set_password(new_password)

    request.user.save(
        update_fields=["password"]
    )

    return Response(
        {
            "detail": "Neno la siri limebadilishwa."
        },
        status=status.HTTP_200_OK,
    )


# ============================================================
# USERS CRUD - SINGLE ENDPOINT
# ============================================================

@api_view(["GET", "POST", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def users_list(request):

    # ========================================================
    # GET: LIST ALL USERS OR GET ONE USER
    # ========================================================

    if request.method == "GET":

        user_id = request.query_params.get("id")

        # GET ONE USER
        if user_id:

            user = _get_user_in_current_mtaa(
                user_id,
                request.user,
            )

            if not user:
                return _error(
                    "Mtumiaji hakupatikana kwenye Mtaa wako.",
                    status.HTTP_404_NOT_FOUND,
                )

            return Response(
                UserSerializer(user).data,
                status=status.HTTP_200_OK,
            )

        # GET ALL USERS IN CURRENT MTAA
        users = User.objects.filter(
            mtaa_id=request.user.mtaa_id
        ).order_by("-created_at")

        serializer = UserSerializer(
            users,
            many=True,
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    # ========================================================
    # POST: CREATE USER
    # ========================================================

    if request.method == "POST":

        if request.user.role != "MCHUNGAJI":

            return _error(
                "Huna ruhusa ya kuongeza mtumiaji.",
                status.HTTP_403_FORBIDDEN,
            )

        serializer = AdminCreateUserSerializer(
            data=request.data,
            context={
                "request": request,
            },
        )

        if not serializer.is_valid():

            return _error(
                "Tafadhali rekebisha taarifa ulizoingiza.",
                status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        try:

            with transaction.atomic():
                user = serializer.save()

            return Response(
                {
                    "success": True,
                    "message": "Mtumiaji amesajiliwa kikamilifu.",
                    "user": UserSerializer(user).data,
                },
                status=status.HTTP_201_CREATED,
            )

        except IntegrityError:

            logger.exception(
                "Integrity error while creating user."
            )

            return _error(
                "Username, simu au taarifa nyingine tayari zinatumika.",
                status.HTTP_400_BAD_REQUEST,
            )

    # ========================================================
    # PUT / PATCH / DELETE
    # ID MUST BE SENT IN REQUEST BODY
    # ========================================================

    user_id = request.data.get("id")

    if not user_id:

        return _error(
            "ID ya mtumiaji inahitajika ndani ya request body.",
            status.HTTP_400_BAD_REQUEST,
        )

    # Check user belongs to the logged-in user's Mtaa
    user = _get_user_in_current_mtaa(
        user_id,
        request.user,
    )

    if not user:

        return _error(
            "Mtumiaji hakupatikana kwenye Mtaa wako.",
            status.HTTP_404_NOT_FOUND,
        )

    # Only MCHUNGAJI can manage other users
    if request.user.role != "MCHUNGAJI":

        return _error(
            "Huna ruhusa ya kufanya mabadiliko ya mtumiaji.",
            status.HTTP_403_FORBIDDEN,
        )

    # ========================================================
    # PUT / PATCH: UPDATE USER
    # ========================================================

    if request.method in ["PUT", "PATCH"]:

        data = request.data.copy()

        # Prevent changing ID and Mtaa through this endpoint
        data.pop("id", None)
        data.pop("mtaa", None)

        serializer = UserSerializer(
            user,
            data=data,
            partial=True,
            context={
                "request": request,
            },
        )

        if not serializer.is_valid():

            return _error(
                "Tafadhali rekebisha taarifa ulizoingiza.",
                status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        try:

            with transaction.atomic():

                updated_user = serializer.save()

            return Response(
                {
                    "success": True,
                    "message": "Taarifa za mtumiaji zimeboreshwa kikamilifu.",
                    "user": UserSerializer(updated_user).data,
                },
                status=status.HTTP_200_OK,
            )

        except IntegrityError:

            logger.exception(
                "Integrity error while updating user."
            )

            return _error(
                "Username, simu au taarifa nyingine tayari zinatumika.",
                status.HTTP_400_BAD_REQUEST,
            )

    # ========================================================
    # DELETE: SOFT DELETE
    # Keep historical treasury records.
    # ========================================================

    if request.method == "DELETE":

        if str(user.pk) == str(request.user.pk):

            return _error(
                "Huwezi kujizima mwenyewe.",
                status.HTTP_400_BAD_REQUEST,
            )

        user.status = "INACTIVE"
        user.is_active = False

        user.save(
            update_fields=["status", "is_active"]
        )

        return Response(
            {
                "success": True,
                "message": "Mtumiaji amezimwa kikamilifu.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )

    return _error(
        "Method haijaungwa mkono.",
        status.HTTP_405_METHOD_NOT_ALLOWED,
    )
