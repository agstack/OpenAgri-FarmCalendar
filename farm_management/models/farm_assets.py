"""Farm asset models: generic assets, crops, animals, machines and sensors."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from .base import NamedHistoricalBaseModel


class FarmAsset(NamedHistoricalBaseModel):
    """Abstract base for things kept on a farm, with a description and an optional parcel.

    Each asset type has its own table. Deleting the parcel leaves the asset without one.
    """
    class Meta:
        """Abstract: only the models built on it get a table."""
        # keep as abstract for now, maybe if we need to query
        # all assets in general, then it would make sense to have a
        # table for this model
        abstract = True

    description = models.TextField(blank=True, null=True)
    parcel = models.ForeignKey('FarmParcel', on_delete=models.SET_NULL,blank=True, null=True,
                               related_name="%(class)ss")


class GenericFarmAsset(NamedHistoricalBaseModel):
    """A farm asset of no specific type, with a description and an optional parcel."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Generic Farm Asset"
        verbose_name_plural = "Generic Farm Assets"

    description = models.TextField(blank=True, null=True)
    parcel = models.ForeignKey('FarmParcel', on_delete=models.SET_NULL,blank=True, null=True,
                               related_name="%(class)ss")

    def __str__(self):
        """Returns the name."""
        return f"{self.name}"


class FarmCrop(FarmAsset):
    """A crop on a farm: species, variety, growth stage and the crop coefficients (Kc) used for irrigation."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Farm Crop"
        verbose_name_plural = "Farm Crops"

    species = models.CharField(max_length=255)
    variety = models.CharField(max_length=255, blank=True, null=True)

    growth_stage = models.CharField(max_length=255, blank=True, null=True)

    kc_init = models.DecimalField(_('Init-season coefficient (Irrigation)'), max_digits=10, decimal_places=2,
                                    blank=True, null=True)
    kc_mid = models.DecimalField(_('Mid-season coefficient (Irrigation)'), max_digits=10, decimal_places=2,
                                   blank=True, null=True)
    kc_end = models.DecimalField(_('End-season coefficient (Irrigation)'), max_digits=10, decimal_places=2,
                                   blank=True, null=True)


    def __str__(self):
        """Returns the name, species, variety and growth stage, joined by " - "."""
        # kc_init, kc_mid, kc_end (initial/mid-season/end-season coefficients).
        return f"{self.name} - {self.species} - {self.variety} - {self.growth_stage}"


class FarmAnimal(FarmAsset):
    """A farm animal: national ID, species, breed, birth date, sex, animal group, entry and leaving dates.

    The name is optional; the castration flag and the previous owner are recorded too.
    """
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Farm Animal"
        verbose_name_plural = "Farm Animals"

    class SexChoices(models.IntegerChoices):
        """Sex of an animal: not given, female or male."""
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
        """Returns species and breed, with the group in brackets after them and the national ID and name before them.

        Parts that are not set are left out.
        """
        s = f"{self.species} - {self.breed}"
        if self.animal_group:
            s += f' ({self.animal_group})'
        if self.name:
            s = f'{self.name} - ' + s
        if self.national_id:
            s = f'{self.national_id} - ' + s
        return s


class AgriculturalMachine(FarmAsset):
    """A farm machine: its type, manufacturer, model, serial number and purchase date, all optional.

    Trailers and simple implements often have no model or serial number, and a second-hand machine's purchase date may
    be unknown. The Weather service uses a drone's model to find its flight limits.
    """
    class MachineType(models.TextChoices):
        """Kinds of farm machine, from tractor to field robot; unspecified by default."""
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
        """The names Django shows for this model, in the admin and in messages."""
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
        """Returns the name, machine type, manufacturer and model, joined by " - "."""
        return (
            f'{self.name} - {self.get_machine_type_display()} - '
            f'{self.manufacturer} - {self.model}'
        )

class FarmSensor(FarmAsset):
    """A sensor on a farm, with its sensor type and a public flag."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Farm Sensor"
        verbose_name_plural = "Farm Sensors"

    sensor_type = models.CharField()
    public = models.BooleanField(default=False)

    def __str__(self):
        """Returns the name and sensor type."""
        return f'{self.name} - {self.sensor_type}'

