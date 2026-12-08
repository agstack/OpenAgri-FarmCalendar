"""Models of the built-in activity types, each tied by ACTIVITY_NAME to its type in the settings."""

import uuid
from django.db import models
from django.utils.translation import gettext_lazy as _

from django.conf import settings

from .base import FarmCalendarActivity, Observation, BaseParcelAreaObservation


class FertilizationOperation(FarmCalendarActivity):
    """A fertilisation operation: the fertiliser applied, the amount with its unit and the application method.

    Its activity type is the built-in "Fertilization" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['fertilization']['name']
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Fertilization Operation"
        verbose_name_plural = "Fertilization Operations"

    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    applied_amount_unit = models.CharField(max_length=255)

    application_method = models.CharField(max_length=255, blank=True, null=True)

    fertilizer = models.ForeignKey('farm_management.Fertilizer', on_delete=models.SET_NULL, blank=True, null=True)



class IrrigationOperation(FarmCalendarActivity):
    """An irrigation operation: the amount of water applied with its unit, and the irrigation system.

    Its activity type is the built-in "Irrigation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['irrigation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Irrigation Operation"
        verbose_name_plural = "Irrigation Operations"

    class IrrigationSystemChoices(models.TextChoices):
        """Irrigation systems: sprinkler (the default), drip, centre pivot, furrow or terraced."""
        SPRINKLER = 'sprinkler', _('Sprinkler')
        DRIP = 'drip', _('Drip')
        CENTRE_PIVOT  = 'centre_pivot', _('Centre Pivot')
        FURROW  = 'furrow', _('Furrow')
        TERRACED  = 'terraced', _('Terraced')

    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    applied_amount_unit = models.CharField(max_length=255)

    irrigation_system = models.CharField(max_length=50, choices=IrrigationSystemChoices.choices,
                                        default=IrrigationSystemChoices.SPRINKLER)


class CropProtectionOperation(FarmCalendarActivity):
    """A crop protection operation: the pesticide applied and the amount with its unit.

    Its activity type is the built-in "Crop Protection" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['crop_protection']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Crop Protection Operation"
        verbose_name_plural = "Crop Protection Operations"

    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    applied_amount_unit = models.CharField(max_length=255)

    pesticide = models.ForeignKey('farm_management.Pesticide', on_delete=models.SET_NULL, blank=True, null=True)


class CropStressIndicatorObservation(Observation):
    """An observation of crop stress: the observed property, value and unit, for one crop.

    Its activity type is the built-in "Crop Stress Indicator" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['crop_stress_indicator']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Crop Stress Indicator Observation"
        verbose_name_plural = "Crop Stress Indicator Observations"

    crop = models.ForeignKey('farm_management.FarmCrop', on_delete=models.CASCADE, blank=False, null=False)

class CropGrowthStageObservation(Observation):
    """An observation of a crop's growth stage: the observed property, value and unit, for one crop.

    Its activity type is the built-in "Crop Growth Stage Observation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['crop_growth_stage']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Crop Growth Stage Observation"
        verbose_name_plural = "Crop Growth Stage Observations"

    crop = models.ForeignKey('farm_management.FarmCrop', on_delete=models.CASCADE, blank=False, null=False)


class YieldPredictionObservation(BaseParcelAreaObservation):
    """A yield prediction, recorded as an observation (property, value and unit) over an area.

    Its activity type is the built-in "Yield Prediction Observation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['yield_prediction']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Yield Prediction Observation"
        verbose_name_plural = "Yield Prediction Observations"


class DiseaseDetectionObservation(BaseParcelAreaObservation):
    """A disease detection, recorded as an observation (property, value and unit) over an area.

    Its activity type is the built-in "Disease Detection Observation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['disease_detection']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Disease Detection Observation"
        verbose_name_plural = "Disease Detection Observations"


class VigorEstimationObservation(BaseParcelAreaObservation):
    """A crop vigour estimate, recorded as an observation (property, value and unit) over an area.

    Its activity type is the built-in "Vigor Estimation Observation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['vigor_estimation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Vigor Estimation Observation"
        verbose_name_plural = "Vigor Estimation Observations"


class SprayingRecommendationObservation(BaseParcelAreaObservation):
    """A spraying recommendation, recorded as an observation over an area, with an optional pesticide.

    Its activity type is the built-in "Spraying Recommendation Observation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['spraying_recommendation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Spraying Recommendation Observation"
        verbose_name_plural = "Spraying Recommendation Observations"

    pesticide = models.ForeignKey('farm_management.Pesticide', on_delete=models.SET_NULL, blank=True, null=True)


class CompostOperation(FarmCalendarActivity):
    """A composting operation on one compost pile, identified by compost_pile_id.

    Other operations, such as compost turning, adding raw material or irrigation, can be linked to it as
    nested activities (their parent_activity).
    Its activity type is the built-in "Compost Operation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['compost_operation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Compost Operation"
        verbose_name_plural = "Compost Operations"

    compost_pile_id = models.CharField('Operated On Compost Pile', max_length=355)



class CompostTurningOperation(FarmCalendarActivity):
    """A compost turning operation; it has no fields of its own.

    It can be linked to its compost operation through parent_activity.
    Its activity type is the built-in "Compost Turning Operation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['compost_turning_operation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Compost Turning Operation"
        verbose_name_plural = "Compost Turning Operations"


class AddRawMaterialOperation(FarmCalendarActivity):
    """An operation that adds raw materials to compost, with the quantity of each material.

    The quantities are AddRawMaterialCompostQuantity records.
    Its activity type is the built-in "Add Raw Material Operation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['add_raw_material_operation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Add Raw Material Operation"
        verbose_name_plural = "Add Raw Material Operations"


    compost_materials = models.ManyToManyField('farm_management.CompostMaterial',
                                               through='farm_activities.AddRawMaterialCompostQuantity')

    def add_compost_materials(self, items):
        """Adds materials and their quantities to the operation, in the order given.

        `items` holds (material name, quantity fields) pairs. Materials not known yet are created, with their change
        history. It takes three queries whatever the number of materials, instead of two per material.
        """
        from simple_history.utils import bulk_create_with_history
        from farm_management.models import CompostMaterial

        names = list(dict.fromkeys(name for name, _ in items))
        stored = list(CompostMaterial.objects.filter(name__in=names))
        known = {material.name: material for material in stored}
        if len(known) < len(stored):
            # Several materials of one name: the same error as get_or_create gave before.
            duplicate = next(name for name in names if sum(material.name == name for material in stored) > 1)
            CompostMaterial.objects.get(name=duplicate)
        new_materials, quantities = [], []
        for name, fields in items:
            # Made in the same order as one at a time before: a material, then its quantity.
            if name not in known:
                known[name] = CompostMaterial(name=name)
                new_materials.append(known[name])
            quantities.append(AddRawMaterialCompostQuantity(operation=self, material=known[name], **fields))
        if new_materials:
            bulk_create_with_history(new_materials, CompostMaterial)
        AddRawMaterialCompostQuantity.objects.bulk_create(quantities)


class AddRawMaterialCompostQuantity(models.Model):
    """The amount, with its unit, of one compost material added in an add-raw-material operation."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Raw Material Quantity for Operation"
        verbose_name_plural = "Raw Material Quantities for Operation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, db_index=True, editable=False, unique=True,
                          blank=False, null=False, verbose_name='ID')

    operation = models.ForeignKey(AddRawMaterialOperation, on_delete=models.CASCADE)
    material = models.ForeignKey('farm_management.CompostMaterial', on_delete=models.CASCADE)

    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    applied_amount_unit = models.CharField(max_length=255)


class AnimalActivity(FarmCalendarActivity):
    """An activity concerning one farm animal.

    Its activity type is the built-in "Animal Activity" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['animal_activity']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Animal Activity"
        verbose_name_plural = "Animal Activities"

    animal = models.ForeignKey('farm_management.FarmAnimal', on_delete=models.SET_NULL, blank=True, null=True)

class AnimalLactatingActivity(AnimalActivity):
    """An animal activity recording lactation: days in milk, lactation number and control.

    It also holds amounts with units for total milk yield, milk yield, RCS, urea, fat, protein and dry matter.
    Its activity type is the built-in "Animal Lactating Activity" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['animal_lactating_activity']['name']

    days_in_milk = models.DecimalField(max_digits=10, decimal_places=2)
    lactation_number = models.DecimalField(max_digits=10, decimal_places=2)
    control = models.CharField(max_length=255)

    total_milk_yield_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total_milk_yield_unit = models.CharField(max_length=255)

    milk_yield_amount = models.DecimalField(max_digits=10, decimal_places=2)
    milk_yield_unit = models.CharField(max_length=255)

    rcs_amount = models.DecimalField(max_digits=10, decimal_places=2)
    rcs_unit = models.CharField(max_length=255)

    urea_amount = models.DecimalField(max_digits=10, decimal_places=2)
    urea_unit = models.CharField(max_length=255)

    fat_amount = models.DecimalField(max_digits=10, decimal_places=2)
    fat_unit = models.CharField(max_length=255)

    protein_amount = models.DecimalField(max_digits=10, decimal_places=2)
    protein_unit = models.CharField(max_length=255)

    dry_matter_amount = models.DecimalField(max_digits=10, decimal_places=2)
    dry_matter_unit = models.CharField(max_length=255)

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Animal Lactating Activity"
        verbose_name_plural = "Animal Lactating Activities"


class CropPlantingActivity(FarmCalendarActivity):
    """Planting of a crop: what it was planted from (seed, seedling, cutting), the amount with its unit, the area.

    Its activity type is the built-in "Crop Planting" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['crop_planting']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Crop Planting Activity"
        verbose_name_plural = "Crop Planting Activities"

    # OCSM term hasAgriCrop
    crop = models.ForeignKey(
        'farm_management.FarmCrop',
        on_delete=models.CASCADE,
        blank=False,
        null=False,
    )

    # OCSM term plantingFrom (e.g. "seed", "seedling", "cutting")
    planting_from = models.CharField(max_length=255, blank=True, null=True)

    # OCSM term hasAppliedAmount -> {unit, numericValue}
    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    applied_amount_unit = models.CharField(max_length=255)

    # OCSM term hasArea
    area = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)

class CropHarvestActivity(FarmCalendarActivity):
    """Harvest of a crop: the amount produced with its unit, and the area.

    Its activity type is the built-in "Crop Harvest" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['crop_harvest']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Crop Harvest Activity"
        verbose_name_plural = "Crop Harvest Activities"

    # OCSM term hasAgriCrop
    crop = models.ForeignKey(
        'farm_management.FarmCrop',
        on_delete=models.CASCADE,
        blank=False,
        null=False,
    )

    # OCSM term productionAmount -> {unit, numericValue}
    production_amount = models.DecimalField(max_digits=10, decimal_places=2)
    production_amount_unit = models.CharField(max_length=255)

    # OCSM term hasArea
    area = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)


class StartCultivationActivity(FarmCalendarActivity):
    """Start of a crop's cultivation cycle, with the cultivation season (e.g. "2026/2027").

    Its activity type is the built-in "Start Cultivation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['start_cultivation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Start Cultivation Activity"
        verbose_name_plural = "Start Cultivation Activities"

    # OCSM term hasAgriCrop
    crop = models.ForeignKey(
        'farm_management.FarmCrop',
        on_delete=models.CASCADE,
        blank=False,
        null=False,
    )

    # OCSM term cultivationSeason (plain string, e.g. "2026/2027")
    cultivation_season = models.CharField(max_length=255, blank=True, null=True)

# probably usefull in the future to setup a generic crop activity sa base for all these as well...
class EndCultivationActivity(FarmCalendarActivity):
    """End of a crop's cultivation cycle, with the cultivation season (e.g. "2026/2027").

    Its activity type is the built-in "End Cultivation" (ACTIVITY_NAME).
    """
    ACTIVITY_NAME = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['end_cultivation']['name']

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "End Cultivation Activity"
        verbose_name_plural = "End Cultivation Activities"

    # OCSM term hasAgriCrop
    crop = models.ForeignKey(
        'farm_management.FarmCrop',
        on_delete=models.CASCADE,
        blank=False,
        null=False,
    )

    # OCSM term cultivationSeason (plain string, e.g. "2026/2027")
    cultivation_season = models.CharField(max_length=255, blank=True, null=True)
