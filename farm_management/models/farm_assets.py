from django.db import models
from django.utils.translation import gettext_lazy as _

from .base import NamedHistoricalBaseModel, BaseModel


class FarmAsset(NamedHistoricalBaseModel):
    class Meta:
        # keep as abstract for now, maybe if we need to query
        # all assets in general, then it would make sense to have a
        # table for this model
        abstract = True

    description = models.TextField(blank=True, null=True)
    parcel = models.ForeignKey('FarmParcel', on_delete=models.SET_NULL,blank=True, null=True,
                               related_name="%(class)ss")


class GenericFarmAsset(NamedHistoricalBaseModel):
    class Meta:
        verbose_name = "Generic Farm Asset"
        verbose_name_plural = "Generic Farm Assets"

    description = models.TextField(blank=True, null=True)
    parcel = models.ForeignKey('FarmParcel', on_delete=models.SET_NULL,blank=True, null=True,
                               related_name="%(class)ss")

    def __str__(self):
        return f"{self.name}"


class FarmCrop(FarmAsset):
    class Meta:
        verbose_name = "Farm Crop"
        verbose_name_plural = "Farm Crops"

    species = models.CharField(max_length=255)
    variety = models.CharField(max_length=255, blank=True, null=True)

    growth_stage = models.CharField(max_length=255, blank=True, null=True)

    kc_init = models.DecimalField(_('Init-season coefficient (Irrigation)'), max_digits=10, decimal_places=2, blank=True, null=True)
    kc_mid = models.DecimalField(_('Mid-season coefficient (Irrigation)'), max_digits=10, decimal_places=2, blank=True, null=True)
    kc_end = models.DecimalField(_('End-season coefficient (Irrigation)'),max_digits=10, decimal_places=2, blank=True, null=True)


    def __str__(self):
        # kc_init, kc_mid, kc_end (initial/mid-season/end-season coefficients).
        return f"{self.name} - {self.species} - {self.variety} - {self.growth_stage}"


class FarmAnimal(FarmAsset):
    class Meta:
        verbose_name = "Farm Animal"
        verbose_name_plural = "Farm Animals"

    class SexChoices(models.IntegerChoices):
        NONE = 0, _('N/A')
        FEMALE = 1, _('Female')
        MALE = 2, _('Male')

    name = models.CharField(_('Name'), max_length=100, blank=True, null=True)
    national_id = models.CharField(_('National ID'), blank=True, null=True)
    species = models.CharField(max_length=255)
    breed = models.CharField(max_length=255, blank=True, null=True)
    birth_date = models.DateTimeField()
    sex = models.IntegerField(choices=SexChoices.choices, default=SexChoices.NONE)
    castrated = models.BooleanField(default=False)
    animal_group = models.CharField(max_length=255, blank=True, null=True)
    entry_date = models.DateField(null=True, blank=True)
    leaving_date = models.DateField(null=True, blank=True)
    previous_owner = models.CharField(max_length=255, null=True, blank=True)

    def __str__(self):
        s = f"{self.species} - {self.breed}"
        if self.animal_group:
            s += f' ({self.animal_group})'
        if self.name:
            s = f'{self.name} - ' + s
        if self.national_id:
            s = f'{self.national_id} - ' + s
        return s


class AgriculturalMachine(FarmAsset):
    class MachineType(models.TextChoices):
        UNSPECIFIED = "unspecified", _("Unspecified")
        TRACTOR = "tractor", _("Tractor")
        HARVESTER = "harvester", _("Harvester")
        SPRAYER = "sprayer", _("Sprayer")
        SEEDER_PLANTER = "seeder_planter", _("Seeder/planter")
        FERTILISER_SPREADER = "fertiliser_spreader", _("Fertiliser spreader")
        TILLAGE_IMPLEMENT = "tillage_implement", _("Tillage implement")
        IRRIGATION_EQUIPMENT = "irrigation_equipment", _("Irrigation equipment")
        UAV = "uav", _("Drone (UAV)")
        MILKING_ROBOT = "milking_robot", _("Milking robot")
        FEEDING_EQUIPMENT = "feeding_equipment", _("Feeding equipment")
        TRAILER_TRANSPORT = "trailer_transport", _("Trailer/transport")
        UTILITY_VEHICLE = "utility_vehicle", _("Utility vehicle")
        LOADER_HANDLER = "loader_handler", _("Loader/handler")
        MANURE_SPREADER = "manure_spreader", _("Manure/slurry spreader")
        MECHANICAL_WEEDER = "mechanical_weeder", _("Mechanical weeder")
        FORAGE_EQUIPMENT = "forage_equipment", _("Forage/hay equipment")
        ORCHARD_VINEYARD_EQUIPMENT = "orchard_vineyard_equipment", _("Orchard/vineyard equipment")
        POST_HARVEST_EQUIPMENT = "post_harvest_equipment", _("Post-harvest equipment")
        MILKING_EQUIPMENT = "milking_equipment", _("Milking parlour/machine")
        BARN_EQUIPMENT = "barn_equipment", _("Barn/manure handling")
        FIELD_ROBOT = "field_robot", _("Field robot")
        COMPOST_EQUIPMENT = "compost_equipment", _("Compost/biomass equipment")
        OTHER = "other", _("Other")

    class Meta:
        verbose_name = "Farm Machine"
        verbose_name_plural = "Farm Machines"

    # Optional: trailers and simple implements often have no model or serial number, and a
    # second-hand machine's purchase date may be unknown. (The Weather service uses a drone's
    # model to find its flight limits; the dashboard asks for it for drones.)
    purchase_date = models.DateField(blank=True, null=True)
    manufacturer = models.CharField(max_length=255, blank=True, default='')
    model = models.CharField(max_length=255, blank=True, default='')
    seria_number = models.CharField(max_length=255, blank=True, default='')
    machine_type = models.CharField(
        _("Machine Type"),
        max_length=32,
        choices=MachineType.choices,
        default=MachineType.UNSPECIFIED,
    )

    def __str__(self):
        return (
            f'{self.name} - {self.get_machine_type_display()} - '
            f'{self.manufacturer} - {self.model}'
        )

class FarmSensor(FarmAsset):
    class Meta:
        verbose_name = "Farm Sensor"
        verbose_name_plural = "Farm Sensors"

    # not sure this should be here... gonna leave out for now
    # data_stream_uri = models.URLField()
    sensor_type = models.CharField()
    public = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.name} - {self.sensor_type}'

