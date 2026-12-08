"""Query-parameter filters for the API lists: parcels and each kind of calendar activity."""

import logging
from functools import lru_cache


from django_filters import rest_framework as filters
from django.utils.translation import gettext_lazy as _

from shapely.errors import ShapelyError
from shapely.wkt import loads
from shapely.geometry import Point

from farm_management.models import FarmParcel
from farm_activities.models import (
    FarmCalendarActivity,
    Alert,
    FertilizationOperation,
    IrrigationOperation,
    CropProtectionOperation,
    YieldPredictionObservation,
    DiseaseDetectionObservation,
    VigorEstimationObservation,
    SprayingRecommendationObservation,
    Observation,
    CropStressIndicatorObservation,
    CropGrowthStageObservation,
    CompostOperation,
    AddRawMaterialOperation,
    CompostTurningOperation,
    AnimalActivity,
    AnimalLactatingActivity,
    CropPlantingActivity,
    CropHarvestActivity,
    StartCultivationActivity,
    EndCultivationActivity,
)


logger = logging.getLogger(__name__)


@lru_cache(maxsize=10)
def is_point_in_geometry(geometry_wkt, point):
    """Whether the point lies inside the WKT geometry; an empty or unreadable geometry doesn't contain it."""
    if not geometry_wkt:
        return False
    try:
        return loads(geometry_wkt).contains(point)
    except ShapelyError as e:
        logger.warning("A parcel boundary can't be read, so it doesn't count as containing the point: %s", e)
        return False


class FarmParcelFilter(filters.FilterSet):
    """Query parameters for the parcel list: `identifier`, `farm`, `parcel_type`, `geo_id`, `status`, `contains_point`.

    `contains_point` takes 'latitude,longitude' (EPSG:4326) and keeps the parcels whose boundary contains that point;
    a value that can't be read gives an empty list.
    """
    contains_point = filters.CharFilter(
        label=_("Contains point (lat,lon)"),
        method='filter_contains_point',
        help_text=_("Filter parcels containing this point. Format (EPSG:4326): 'latitude,longitude'")
    )

    class Meta:
        """The model the list belongs to and the fields it can be filtered on."""
        model = FarmParcel
        fields = ['identifier', 'farm', 'parcel_type', 'geo_id', 'status']

    def filter_contains_point(self, queryset, _name, value):
        """Filter farm parcels that contain the given point.

        Input format: "latitude,longitude" (WGS84 coordinates) Both point and parcel geometries are in EPSG:4326.
        """
        try:
            lat, lon  = map(float, value.split(','))
            point = Point(lon, lat)

            query_set_values = queryset.values_list('id', 'geometry')

            matching_ids = [
                parcel_id for parcel_id, geometry in query_set_values
                if is_point_in_geometry(geometry, point)
            ]

            return queryset.filter(id__in=matching_ids)

        except (ValueError, TypeError, AttributeError):
            return queryset.none()

class BaseCalendarActivityFilter(filters.FilterSet):
    """Base of the activity filters: `fromDate` and `toDate` bound the start time (both inclusive).

    By default it also offers `title`, `activity_type`, `parcel` and `responsible_agent`; each subclass names its
    model and may list other fields.
    """
    fromDate = filters.DateTimeFilter(field_name='start_datetime', lookup_expr='gte')
    toDate = filters.DateTimeFilter(field_name='start_datetime', lookup_expr='lte')

    class Meta:
        """The model the list belongs to and the fields it can be filtered on."""
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class FarmCalendarActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the list of all activities.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = FarmCalendarActivity

class AlertFilter(BaseCalendarActivityFilter):
    """Query parameters for the alert list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `severity`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = Alert
        fields = ['title', 'activity_type', 'parcel', 'severity']

class FertilizationOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the fertilisation operation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = FertilizationOperation
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class IrrigationOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the irrigation operation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = IrrigationOperation
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class CropProtectionOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the crop protection operation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CropProtectionOperation
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class ObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the observation list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = Observation
        fields = ['title', 'activity_type', 'parcel']

class CropStressIndicatorObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the crop stress indicator observation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CropStressIndicatorObservation
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class CropGrowthStageObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the crop growth stage observation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `responsible_agent`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CropGrowthStageObservation
        fields = ['title', 'activity_type', 'parcel', 'responsible_agent']

class YieldPredictionObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the yield prediction list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = YieldPredictionObservation
        fields = ['title', 'activity_type', 'parcel']

class DiseaseDetectionObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the disease detection list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = DiseaseDetectionObservation
        fields = ['title', 'activity_type', 'parcel']

class VigorEstimationObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the vigour estimation list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = VigorEstimationObservation
        fields = ['title', 'activity_type', 'parcel']

class SprayingRecommendationObservationFilter(BaseCalendarActivityFilter):
    """Query parameters for the spraying recommendation list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = SprayingRecommendationObservation
        fields = ['title', 'activity_type', 'parcel']

class CompostOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the compost operation list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `compost_pile_id`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CompostOperation
        fields = ['title', 'activity_type', 'parcel', 'compost_pile_id']

class AddRawMaterialOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the list of raw material additions.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = AddRawMaterialOperation
        fields = ['title', 'activity_type', 'parcel']

class CompostTurningOperationFilter(BaseCalendarActivityFilter):
    """Query parameters for the compost turning operation list.

    `fromDate`, `toDate`, `title`, `activity_type` and `parcel`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CompostTurningOperation
        fields = ['title', 'activity_type', 'parcel']

class AnimalActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the animal activity list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `animal`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = AnimalActivity
        fields = ['title', 'activity_type', 'parcel', 'animal']

class AnimalLactatingActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the list of lactation records.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `animal`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = AnimalLactatingActivity
        fields = ['title', 'activity_type', 'parcel', 'animal']

class CropPlantingActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the crop planting list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `crop`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CropPlantingActivity
        fields = ['title', 'activity_type', 'parcel', 'crop']

class CropHarvestActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the crop harvest list.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel` and `crop`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = CropHarvestActivity
        fields = ['title', 'activity_type', 'parcel', 'crop']

class StartCultivationActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the list of cultivation starts.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel`, `crop` and `cultivation_season`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = StartCultivationActivity
        fields = ['title', 'activity_type', 'parcel', 'crop', 'cultivation_season']


class EndCultivationActivityFilter(BaseCalendarActivityFilter):
    """Query parameters for the list of cultivation ends.

    `fromDate`, `toDate`, `title`, `activity_type`, `parcel`, `crop` and `cultivation_season`.
    """
    class Meta(BaseCalendarActivityFilter.Meta):
        """The model the list belongs to and the fields it can be filtered on."""
        model = EndCultivationActivity
        fields = ['title', 'activity_type', 'parcel', 'crop', 'cultivation_season']
