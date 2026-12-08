"""Abstract base models and the manager that hides soft-deleted records."""

import logging
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords



from farm_management.asset_registry.agstack import AgstackClient

logger = logging.getLogger(__name__)


class BaseModel(models.Model):
    """Abstract base for records with a UUID primary key, a status and a change history.

    Records are soft-deleted: soft_delete sets the status to DELETED and fills deleted_at, and ActivePageManager leaves
    them out. created_at and updated_at are set automatically, and simple_history keeps a history table for every model
    built on it.
    """
    class BaseModelStatus(models.IntegerChoices):
        """Record status: inactive, active or deleted."""
        INACTIVE = 0, 'Inactive'
        ACTIVE = 1, 'Active'
        DELETED = 2, 'Deleted'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, db_index=True, editable=False, unique=True,
                          blank=False, null=False, verbose_name='ID')

    status = models.IntegerField(choices=BaseModelStatus.choices, default=BaseModelStatus.ACTIVE, verbose_name='Status')
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name='Deleted At')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Created At')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Updated At')

    # Dynamically set the history table name based on the model name
    history = HistoricalRecords(inherit=True)

    class Meta:
        """Abstract: only the models built on it get a table."""
        abstract = True

    def soft_delete(self):
        """Marks the record as deleted and sets deleted_at, without removing the row."""
        self.status = self.BaseModelStatus.DELETED
        self.deleted_at = timezone.now()
        self.save(update_fields=['status', 'deleted_at'])


class LocationBaseModel(models.Model):
    """Abstract base for records with a location: latitude, longitude, a WKT geometry (EPSG:4326) and its geo ID."""
    latitude = models.DecimalField(_('Latitude'), max_digits=17, decimal_places=14, blank=True, null=True)
    longitude = models.DecimalField(_('Longitude'), max_digits=17, decimal_places=14, blank=True, null=True)

    geometry = models.TextField(_('Geometry (WKT EPSG:4326)'), blank=True, null=True)
    geo_id = models.CharField(_('Geographic Data ID'), unique=False, blank=True, null=True)

    class Meta:
        """Abstract: only the models built on it get a table."""
        abstract = True

    def _check_geometry_is_new(self, geometry):
        if self.pk is None:
            return True

        query = self.__class__.objects.filter(pk=self.pk).values('geometry')
        if not query.exists():
            return True
        prev_geometry = query.get()['geometry']
        return prev_geometry != geometry

    def save(self, *args, **kwargs):
        """Sets geo_id from the geometry, then saves.

        When AGSTACK_ASSET_REGISTY_API_URL is set, a new or changed geometry is registered with the AgStack asset
        registry and geo_id becomes AGSTACK_GEOID_PREFIX plus AgStack's geo ID. If that fails, the error is raised
        unless AGSTACK_AUTO_FALLBACK is on; then a warning is logged and a local ID is used. Without AgStack the geo ID
        is a UUID derived from the geometry text. Without a geometry, geo_id is cleared.
        """
        if self.geometry:
            if settings.AGSTACK_ASSET_REGISTY_API_URL:
                if self._check_geometry_is_new(self.geometry):
                    try:
                        agstack_client = AgstackClient()
                        self.geo_id = (f'{settings.AGSTACK_GEOID_PREFIX}'
                                       f'{agstack_client.register_field_boundary(self.geometry)}')
                    except Exception:
                        if not settings.AGSTACK_AUTO_FALLBACK:
                            raise
                        # fallback to internal id UUID based on the geometry string
                        logger.warning("The AgStack asset registry failed; the geometry gets a local geo ID instead",
                                       exc_info=True)
                        self.geo_id = uuid.uuid5(uuid.NAMESPACE_DNS, self.geometry)
            else:
                # Generate UUID based on the geometry string
                self.geo_id = uuid.uuid5(uuid.NAMESPACE_DNS, self.geometry)
        elif not self.geometry:
            self.geo_id = None
        super().save(*args, **kwargs)

    @property
    def coordinates(self):
        """Latitude and longitude as "lat, lon" text, or "0.0,0.0" when either is missing."""
        if self.latitude is not None and self.longitude is not None:
            return f"{self.latitude}, {self.longitude}"
        return "0.0,0.0"


class ActivePageManager(models.Manager):
    """Manager that leaves out soft-deleted records; inactive ones are kept."""
    def get_queryset(self):
        """Returns the records whose status is below DELETED."""
        # Exclude records with status set to DELETED (status=2)
        return super().get_queryset().filter(status__lt=BaseModel.BaseModelStatus.DELETED)


class NamedHistoricalBaseModel(BaseModel):
    """Abstract BaseModel with a name, which is also its text form."""
    name = models.CharField(max_length=100)

    class Meta:
        """Abstract: only the models built on it get a table."""
        abstract = True

    def __str__(self):
        """Returns the name."""
        return self.name
