"""Form factory for the farm asset pages (generic assets, crops, animals and machines)."""

from django import forms
from django.forms import modelform_factory

from dal import autocomplete


def get_generic_farm_asset_form(model):
    """Builds a model form with every field of the given farm asset model except id and deleted_at.

    Date fields get the browser's date or date-and-time input, animal_group an autocomplete list and previous_owner a
    placeholder; widgets for fields the model does not have are ignored.
    """
    GenericFarmAssetForm = modelform_factory(
        model,
        fields="__all__",
        exclude=['id', 'deleted_at'],
        widgets={
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),  # a day; the hour said nothing
            'purchase_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'animal_group': autocomplete.ListSelect2(url='animal-group-autocomplete'),

            'entry_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'leaving_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'previous_owner': forms.TextInput(attrs={'placeholder': 'Previous owner name'}),
        },
    )
    return GenericFarmAssetForm
