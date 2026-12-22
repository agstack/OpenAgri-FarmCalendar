"""API viewsets for farms and parcels."""

from rest_framework import permissions, viewsets
from farm_management.models import (
    Farm,
    FarmParcel,
)
from ..serializers import (
    FarmSerializer,
    FarmParcelSerializer,
)

from ..filters import FarmParcelFilter
from .common import ProtectedDestroyMixin


class FarmViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    """API endpoint that allows Farm to be viewed or edited. Deleted farms are not served, as on the pages."""
    queryset = Farm.active_objects.all().prefetch_related('farm_parcels').order_by('-created_at')
    serializer_class = FarmSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['name', 'status']


class FarmParcelViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    """API endpoint that allows FarmParcel to be viewed or edited. Deleted parcels are not served, as on the pages."""
    queryset = FarmParcel.active_objects.all().prefetch_related('farmcrops').order_by('-created_at')
    serializer_class = FarmParcelSerializer
    permission_classes = [permissions.IsAuthenticated]

    filterset_class = FarmParcelFilter


