"""Form factory for the fertiliser and pesticide pages."""

from django.forms import modelform_factory

def get_generic_treatment_materials_form(model):
    """Builds a model form with every field of the given treatment material model except id and deleted_at."""
    GenericTreatmentMaterialsForm = modelform_factory(
        model,
        fields="__all__",
        exclude=['id', 'deleted_at'],
    )
    return GenericTreatmentMaterialsForm
