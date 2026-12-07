from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Mtaa, Church, Settings
from .serializers import MtaaSerializer, ChurchSerializer, SettingsSerializer


# ============================================================
# MTAA — PUBLIC (bila auth)
# ============================================================
class MtaaListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Mtaa.objects.all().order_by("name")
        return Response(MtaaSerializer(qs, many=True).data)

    def post(self, request):
        s = MtaaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data, status=status.HTTP_201_CREATED)


class MtaaDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Mtaa, pk=pk)
        return Response(MtaaSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Mtaa, pk=pk)
        s = MtaaSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def delete(self, request, pk):
        get_object_or_404(Mtaa, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ============================================================
# CHURCHES — PUBLIC
# ============================================================
class ChurchListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Church.objects.all().order_by("name")
        mtaa_id = request.query_params.get("mtaa")
        status_param = request.query_params.get("status")
        if mtaa_id:
            qs = qs.filter(mtaa_id=mtaa_id)
        if status_param:
            qs = qs.filter(status=status_param)
        return Response(ChurchSerializer(qs, many=True).data)

    def post(self, request):
        s = ChurchSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data, status=status.HTTP_201_CREATED)


class ChurchDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Church, pk=pk)
        return Response(ChurchSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Church, pk=pk)
        s = ChurchSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def delete(self, request, pk):
        get_object_or_404(Church, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ============================================================
# SETTINGS — PUBLIC (kwa uthabiti wa frontend)
# ============================================================
class SettingsListCreate(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Settings.objects.all()
        return Response(SettingsSerializer(qs, many=True).data)

    def post(self, request):
        s = SettingsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data, status=status.HTTP_201_CREATED)


class SettingsDetail(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        obj = get_object_or_404(Settings, pk=pk)
        return Response(SettingsSerializer(obj).data)

    def put(self, request, pk):
        obj = get_object_or_404(Settings, pk=pk)
        s = SettingsSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def delete(self, request, pk):
        get_object_or_404(Settings, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)