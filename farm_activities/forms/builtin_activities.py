"""Forms for the built-in activity types, used by the register and edit activity pages."""


from django.core.exceptions import ValidationError
from django import forms

from dal import autocomplete


from ..models import (
    CompostOperation,
    AddRawMaterialOperation,
    FertilizationOperation,
    IrrigationOperation,
    CropProtectionOperation,
    CropStressIndicatorObservation,
    CropGrowthStageObservation,
    CompostTurningOperation,
    YieldPredictionObservation,
    DiseaseDetectionObservation,
    VigorEstimationObservation,
    SprayingRecommendationObservation,
    AnimalActivity,
    AnimalLactatingActivity,
    CropPlantingActivity,
    CropHarvestActivity,
    StartCultivationActivity,
    EndCultivationActivity,
)

from .base import (
    FarmCalendarActivityForm,
    ObservationForm,
    NestedActivityForm,
    ParentActivityForm,
)
from .widgets import CompostMaterialsWidget


# The catalogues hold tens of thousands of fertilisers and pesticides: the field is a search box that asks the
# autocomplete view for matches and renders only the chosen material, not a drop-down of the whole catalogue.
def material_search(url, placeholder):
    return autocomplete.ModelSelect2(url=url, attrs={'data-placeholder': placeholder, 'data-minimum-input-length': 1})


class FertilizationOperationForm(FarmCalendarActivityForm):
    """Form for a fertilisation operation: the common activity fields, fertiliser, amount, unit and method."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = FertilizationOperation
        widgets = {**FarmCalendarActivityForm.Meta.widgets,
                   'fertilizer': material_search('fertilizer-autocomplete', 'Type to search the fertilisers')}


class CropProtectionOperationForm(FarmCalendarActivityForm):
    """Form for a crop protection operation: the common activity fields, pesticide, amount and unit."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CropProtectionOperation
        widgets = {**FarmCalendarActivityForm.Meta.widgets,
                   'pesticide': material_search('pesticide-autocomplete', 'Type to search the pesticides')}


class CropStressIndicatorObservationForm(ObservationForm):
    """Form for a crop stress indicator observation, with the crop; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CropStressIndicatorObservation


class CropGrowthStageObservationForm(ObservationForm):
    """Form for a crop growth stage observation, with the crop; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CropGrowthStageObservation


class YieldPredictionObservationForm(ObservationForm):
    """Form for a yield prediction observation, with the area; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = YieldPredictionObservation


class DiseaseDetectionObservationForm(ObservationForm):
    """Form for a disease detection observation, with the area; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = DiseaseDetectionObservation


class VigorEstimationObservationForm(ObservationForm):
    """Form for a vigour estimation observation, with the area; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = VigorEstimationObservation


class SprayingRecommendationObservationForm(ObservationForm):
    """Form for a spraying recommendation, with the area and pesticide; it can be part of another activity."""
    class Meta(ObservationForm.Meta):
        """The model the form edits and the fields it shows."""
        model = SprayingRecommendationObservation
        widgets = {**ObservationForm.Meta.widgets,
                   'pesticide': material_search('pesticide-autocomplete', 'Type to search the pesticides')}


class CompostOperationForm(ParentActivityForm):
    """Form for a compost operation; when editing, it lists the operations nested under it."""
    class Meta(ParentActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CompostOperation


class IrrigationOperationForm(NestedActivityForm):
    """Form for an irrigation operation, which can be part of another activity such as a compost operation."""
    class Meta(NestedActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = IrrigationOperation


class CompostTurningOperationForm(NestedActivityForm):
    """Form for a compost turning operation, which can be part of another activity such as a compost operation."""
    class Meta(NestedActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CompostTurningOperation

class AddRawMaterialOperationForm(NestedActivityForm):
    """Form for an add-raw-material operation, with the materials entered as rows of name, quantity and unit.

    The rows travel as JSON in compost_materials_json (CompostMaterialsWidget); when editing, they are filled
    from the stored quantities. The operation can be part of another activity such as a compost operation.
    """
    compost_materials_json = forms.JSONField(
        label='Compost Materials',
        required=False,  # Make this field optional if needed
        widget=CompostMaterialsWidget()
    )

    class Meta(NestedActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = AddRawMaterialOperation
        exclude = ['compost_materials']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            compost_quantities = self.instance.compost_materials.through.objects.filter(operation=self.instance)
            self.initial['compost_materials_json'] = [{
                'material_name': compost_quantity.material.name,
                'quantity': str(compost_quantity.applied_amount),
                'unit': compost_quantity.applied_amount_unit,
            } for compost_quantity in compost_quantities]

    def clean_compost_materials_json(self):
        """Checks that the materials are a list of dictionaries, each with material_name, quantity and unit."""
        data = self.cleaned_data.get('compost_materials_json')
        if not isinstance(data, list):
            raise ValidationError("The data should be a list of materials with quantity and unit.")

        for item in data:
            if not isinstance(item, dict):
                raise ValidationError("Each item should be a dictionary.")
            if 'material_name' not in item or 'quantity' not in item or 'unit' not in item:
                raise ValidationError("Each dictionary must have 'material_name', 'quantity', and 'unit'.")

        return data

    def save(self, commit=True):  # noqa: ARG002 - Django calls save(commit=...)
        """Saves the operation, then replaces its materials with those in the list.

        Materials not known yet are created. It always saves to the database, whatever commit says.
        """
        instance = super().save(commit=True)

        # Now, handle the intermediary model based on the JSON data
        compost_materials_data = self.cleaned_data.get('compost_materials_json', [])

        # Clear existing relationships (if any)
        instance.compost_materials.clear()

        # Create the intermediary model objects from the JSON data
        instance.add_compost_materials([
            (item['material_name'], {'applied_amount': item['quantity'], 'applied_amount_unit': item['unit']})
            for item in compost_materials_data
        ])
        return instance


class AnimalActivityForm(ParentActivityForm):
    """Form for an animal activity; when editing, it lists the activities nested under it."""
    class Meta(ParentActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = AnimalActivity

class AnimalLactatingActivityForm(ParentActivityForm):
    """Form for an animal lactating activity; when editing, it lists the activities nested under it."""
    class Meta(ParentActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = AnimalLactatingActivity


class CropPlantingActivityForm(FarmCalendarActivityForm):
    """Form for a crop planting activity: the common activity fields, crop, planted from, amount, unit and area."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CropPlantingActivity


class CropHarvestActivityForm(FarmCalendarActivityForm):
    """Form for a crop harvest activity: the common activity fields, crop, production amount, unit and area."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = CropHarvestActivity

class StartCultivationActivityForm(FarmCalendarActivityForm):
    """Form for a start cultivation activity: the common activity fields, crop and cultivation season."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = StartCultivationActivity

class EndCultivationActivityForm(FarmCalendarActivityForm):
    """Form for an end cultivation activity: the common activity fields, crop and cultivation season."""
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = EndCultivationActivity
