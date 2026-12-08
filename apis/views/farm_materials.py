"""API viewsets for the fertiliser and pesticide catalogues, with search and optional paging."""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, viewsets

from farm_management.models import (
    Fertilizer,
    Pesticide,
)
from ..pagination import OptionalPageNumberPagination
from ..serializers import (
    FertilizerSerializer,
    PesticideSerializer
)

# Catalogues can hold tens of thousands of entries. Both endpoints accept an optional
# ``search`` term (matched, case-insensitively, against name, active substance,
# target and description) and optional ``page`` / ``page_size`` parameters.
# Without them the response is unchanged: the full list.
CATALOGUE_SEARCH_FIELDS = ['name', 'active_substance', 'targeted_towards', 'description']


class FertilizerViewSet(viewsets.ModelViewSet):
    """API endpoint that allows Fertilizer to be viewed or edited.

    Optional query parameters: ``search``, ``page``, ``page_size`` (max 500).
    """
    queryset = Fertilizer.objects.all().order_by('name')   # a catalogue reads alphabetically
    serializer_class = FertilizerSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['name', 'status']
    search_fields = CATALOGUE_SEARCH_FIELDS
    pagination_class = OptionalPageNumberPagination



class PesticideViewSet(viewsets.ModelViewSet):
    """API endpoint that allows Pesticide to be viewed or edited.

    Optional query parameters: ``search``, ``page``, ``page_size`` (max 500).
    """
    queryset = Pesticide.objects.all().order_by('name')
    serializer_class = PesticideSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['name', 'status']
    search_fields = CATALOGUE_SEARCH_FIELDS
    pagination_class = OptionalPageNumberPagination
