# churches/serializers.py
from rest_framework import serializers
from .models import Mtaa, Church, Settings


class MtaaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mtaa
        fields = "__all__"


class ChurchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Church
        fields = "__all__"


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Settings
        fields = "__all__"