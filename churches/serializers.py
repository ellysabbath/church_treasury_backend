from rest_framework import serializers
from .models import Mtaa, Church, Settings


class MtaaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mtaa
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class ChurchSerializer(serializers.ModelSerializer):
    mtaa_name = serializers.CharField(source="mtaa.name", read_only=True)

    class Meta:
        model = Church
        fields = [
            "id", "mtaa", "mtaa_name", "name", "code", "address",
            "phone", "email", "sec_account", "logo_url", "status",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Settings
        fields = "__all__"