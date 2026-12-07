from rest_framework import serializers
from .models import User, OTPCode


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    church_name = serializers.CharField(source="church.name", read_only=True)
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "id", "mtaa", "church", "church_name", "username", "name",
            "role", "role_display", "email", "phone", "address",
            "baptized", "baptism_date", "profile_picture",
            "status", "notes", "created_at", "updated_at", "password",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def create(self, validated):
        password = validated.pop("password", None)
        user = User(**validated)
        if password:
            user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated):
        password = validated.pop("password", None)
        for k, v in validated.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField()
    username = serializers.CharField()
    phone = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(min_length=4)
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES)
    church = serializers.UUIDField(required=False, allow_null=True)
    baptized = serializers.BooleanField(default=False)


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField()
    purpose = serializers.ChoiceField(choices=["REGISTER", "RESET_PASSWORD"])


class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField()
    code = serializers.CharField(min_length=6, max_length=6)
    purpose = serializers.ChoiceField(choices=["REGISTER", "RESET_PASSWORD"])


class ResetOtpVerifySerializer(serializers.Serializer):
    """Verify OTP ya reset peke yake (bila kubadilisha password bado)."""
    phone = serializers.CharField()
    code = serializers.CharField(min_length=6, max_length=6)


class ResetPasswordSerializer(serializers.Serializer):
    """Weka password mpya kwa kutumia reset_token."""
    reset_token = serializers.CharField()
    new_password = serializers.CharField(min_length=4)