"""Pages for listing, adding and editing farm assets: generic assets, crops, animals and machines."""

import json

from django.contrib import messages
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views.generic.list import ListView
from django.views.generic.base import View
from django.views.generic.edit import FormMixin, UpdateView
from django.conf import settings


from farm_management.models import (
    FarmAsset, GenericFarmAsset,
    FarmCrop, FarmAnimal, AgriculturalMachine
)
from farm_management.constants import ERROR_PROCESSING
from farm_management.forms import get_generic_farm_asset_form



class BaseFarmAssetListManagementView(LoginRequiredMixin, ListView, FormMixin):
    """Base for the list page of one farm asset type, with a form to add a new asset.

    The page gets all assets of the type as JSON for its table, and the URL of the matching API list endpoint. Sign-in
    is required.
    """
    model = FarmAsset
    template_name = "farm_management/farm_assets/farm_assets.html"
    context_object_name = 'objects'
    success_url = reverse_lazy('FarmAsset')
    asset_base_url = reverse_lazy('farm_assets')
    form_class = None  # Form for creating/editing FarmAsset instances
    datatable_fields = ['name', 'parcel']

    def get_asset_base_api_url(self):
        """Returns the URL of the API list endpoint for the model."""
        asset_base_api_url = reverse_lazy(f'{self.model._meta.model_name}-list',
                                          kwargs={'version': settings.SHORT_API_VERSION})
        return asset_base_api_url

    def pre_serialize_query_set(self):
        """Returns the assets as table rows: each field as text, the parcel by its text form, the status as a number."""
        queryset = self.get_queryset()
        queryset = queryset.select_related('parcel')

        annotated_data = []
        for obj in queryset:
            farm_parcel_str = str(obj.parcel)

            fields = {field.name: str(getattr(obj, field.name)) for field in obj._meta.fields}
            fields['status'] = obj.status
            fields['parcel'] = str(farm_parcel_str)
            # Add the object data, including the related FarmParcel name
            annotated_data.append({
                'pk': str(obj.pk),
                'fields': fields,
            })
        return annotated_data

    def get_context_data(self, **kwargs):
        """Adds the asset rows as JSON, the add form, the table settings and the API URL to the page context."""
        context = ListView.get_context_data(self, **kwargs)

        context['data_json'] = json.dumps(list(self.pre_serialize_query_set()))

        form = self.get_form()

        context['form'] = form
        context['row_id_field'] = 'pk'  # Use 'pk' as the unique identifier
        context['asset_base_url'] = self.asset_base_url
        context['asset_base_api_url'] = self.get_asset_base_api_url()
        context['table_id'] = f'{self.model.__name__}Table'
        context['datatable_fields'] = self.datatable_fields
        context['filter_field'] = getattr(self, 'filter_field', None)
        context['model_name'] = self.model._meta.verbose_name
        context['id_edit'] = False

        return context

    def post(self, request, *_args, **_kwargs):
        """Saves a new asset from the form and redirects to success_url with a success message.

        An invalid form shows the list page again with an error message.
        """
        self.object_list = self.get_queryset()
        context = self.get_context_data()
        form = self.get_form()
        if form.is_valid():
            form.save()

            messages.success(request, f"{self.model.__name__} saved successfully.")
            return self.form_valid(form)
        messages.error(request, ERROR_PROCESSING)

        return self.render_to_response(context)

    def render_to_response(self, context, **response_kwargs):
        """Renders the page; this only calls the parent method."""
        return super().render_to_response(context, **response_kwargs)


class BaseFarmAssetUpdateView(LoginRequiredMixin, UpdateView):
    """Base for the page that edits one farm asset; sign-in is required and saving redirects to success_url."""
    model = None
    form_class = None
    template_name = 'farm_management/farm_assets/farm_crops.html'
    success_url = reverse_lazy('farm_crops')

    def get_context_data(self, **kwargs):
        """Adds the edit flag, the list page URL and the model's display name to the page context."""
        context = super().get_context_data(**kwargs)
        context['is_edit'] = True
        context['asset_base_url'] = self.success_url
        context['model_name'] = self.model._meta.verbose_name
        return context

class GenericFarmAssetUpdateView(BaseFarmAssetUpdateView):
    """Edit page for one generic farm asset; saving returns to the generic assets list."""
    model = GenericFarmAsset
    form_class = get_generic_farm_asset_form(GenericFarmAsset)
    template_name = 'farm_management/farm_assets/farm_assets.html'
    success_url = reverse_lazy('generic_farm_assets')


class GenericFarmAssetListView(BaseFarmAssetListManagementView):
    """List page for generic farm assets, with a form to add one; the table shows name and parcel."""
    model = GenericFarmAsset
    template_name = "farm_management/farm_assets/farm_assets.html"
    success_url = reverse_lazy('generic_farm_assets')
    asset_base_url = reverse_lazy('generic_farm_assets')
    form_class = get_generic_farm_asset_form(GenericFarmAsset)
    datatable_fields = ['name', 'parcel']


class FarmCropUpdateView(BaseFarmAssetUpdateView):
    """Edit page for one farm crop; saving returns to the farm crops list."""
    model = FarmCrop
    form_class = get_generic_farm_asset_form(FarmCrop)
    template_name = 'farm_management/farm_assets/farm_assets.html'
    success_url = reverse_lazy('farm_crops')


class FarmCropListView(BaseFarmAssetListManagementView):
    """List page for farm crops, with a form to add one; the table shows name, growth stage and parcel."""
    model = FarmCrop
    template_name = "farm_management/farm_assets/farm_assets.html"
    success_url = reverse_lazy('farm_crops')
    asset_base_url = reverse_lazy('farm_crops')
    form_class = get_generic_farm_asset_form(FarmCrop)
    datatable_fields = ['name', 'growth_stage' ,'parcel']


class FarmAnimalUpdateView(BaseFarmAssetUpdateView):
    """Edit page for one farm animal; saving returns to the farm animals list."""
    model = FarmAnimal
    form_class = get_generic_farm_asset_form(FarmAnimal)
    template_name = 'farm_management/farm_assets/farm_assets.html'
    success_url = reverse_lazy('farm_animals')


class FarmAnimalListView(BaseFarmAssetListManagementView):
    """List page for farm animals, with a form to add one.

    The table shows national ID, species, breed, animal group, parcel, entry and leaving dates and previous owner.
    """
    model = FarmAnimal
    template_name = "farm_management/farm_assets/farm_assets.html"
    success_url = reverse_lazy('farm_animals')
    asset_base_url = reverse_lazy('farm_animals')
    form_class = get_generic_farm_asset_form(FarmAnimal)
    datatable_fields = ['national_id', 'species', 'breed', 'animal_group', 'parcel', 'entry_date', 'leaving_date',
                        'previous_owner']
    filter_field = 'species'  # a drop-down over the table to show one species


class AgriculturalMachineUpdateView(BaseFarmAssetUpdateView):
    """Edit page for one farm machine; saving returns to the farm machines list."""
    model = AgriculturalMachine
    form_class = get_generic_farm_asset_form(AgriculturalMachine)
    template_name = 'farm_management/farm_assets/farm_assets.html'
    success_url = reverse_lazy('agri_machines')


class AgriculturalMachineListView(BaseFarmAssetListManagementView):
    """List page for farm machines, with a form to add one; the table shows name, model and parcel."""
    model = AgriculturalMachine
    template_name = "farm_management/farm_assets/farm_assets.html"
    success_url = reverse_lazy('agri_machines')
    asset_base_url = reverse_lazy('agri_machines')
    form_class = get_generic_farm_asset_form(AgriculturalMachine)
    datatable_fields = ['name', 'model', 'parcel', ]


class AnimalGroupAutocomplete(LoginRequiredMixin, View):
    """Suggestions for the animal group field of the animal form; sign-in is required."""
    def get(self, request, *_args, **_kwargs):
        """Returns as JSON the distinct animal group names that contain the "term" parameter, ignoring case.

        Without "term" the list is empty.
        """
        if 'term' in request.GET:
            qs = FarmAnimal.objects.filter(animal_group__icontains=request.GET.get('term'))
            animal_groups = list(set(qs.values_list('animal_group', flat=True)))
            return JsonResponse(animal_groups, safe=False)
        return JsonResponse([], safe=False)
