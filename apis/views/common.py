"""Shared behaviour of the API viewsets."""

from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response


class ProtectedDestroyMixin:
    """DELETE answers 409 instead of a server error when records still hang off the object.

    Activities point at their type, parcel and crop with PROTECT, so a type, parcel, farm or crop that calendar
    entries use stays; deleting it used to take every entry under it with it, for every farm.
    """

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError as error:
            name = self.get_queryset().model._meta.verbose_name
            return Response(
                {'detail': f'This {name} is used by {len(error.protected_objects)} record(s) and cannot be deleted.'},
                status=status.HTTP_409_CONFLICT,
            )
