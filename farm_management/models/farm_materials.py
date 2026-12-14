"""Treatment material models: fertilisers, pesticides and compost materials."""

from django.db import models

from .base import NamedHistoricalBaseModel


class TreatmentMaterials(NamedHistoricalBaseModel):
    """Abstract base for products applied on a farm: description, cost and price unit, active substance and target."""
    class Meta:
        """Abstract: only the models built on it get a table."""
        # keep as abstract for now, maybe if we need to query
        # all assets in general, then it would make sense to have a
        # table for this model
        abstract = True

    description = models.TextField(blank=True, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    price_unit = models.CharField(max_length=255)
    active_substance = models.CharField(max_length=255)
    targeted_towards = models.CharField(max_length=255)

    def __str__(self):
        """Returns the name and active substance."""
        return f'{self.name} - {self.active_substance}'

class Fertilizer(TreatmentMaterials):
    """A fertiliser product, with its nutrient concentration (NPK ratio, for example 15-2-15)."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Fertilizer"
        verbose_name_plural = "Fertilizers"

    # NPK ratio, e.g. "15-2-15" or "5-5-5 + 10%" (optional organic content); may be left empty
    nutrient_concentration = models.CharField(max_length=64, blank=True, default='')

    def __str__(self):
        """Returns the name, active substance and nutrient concentration."""
        return ' - '.join(part for part in (self.name, self.active_substance, self.nutrient_concentration) if part)


class Pesticide(TreatmentMaterials):
    """A pesticide product, with its pre-harvest interval."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Pesticide"
        verbose_name_plural = "Pesticides"

    preharvest_interval = models.IntegerField(default=0)

    def __str__(self):
        """Returns the name, active substance and pre-harvest interval."""
        return f'{self.name} - {self.active_substance} - {self.preharvest_interval}'


class CompostMaterial(NamedHistoricalBaseModel):
    """A raw material for compost, known by its name; add raw material operations record the quantities used."""
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Compost Material"
        verbose_name_plural = "Compost Materials"


    def __str__(self):
        """Returns the name."""
        return f'{self.name}'
