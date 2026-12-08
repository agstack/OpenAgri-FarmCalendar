"""Pages for listing, adding and editing fertilisers and pesticides."""


from django.core.serializers import serialize
from django.contrib import messages
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic.list import ListView
from django.views.generic.edit import FormMixin, UpdateView
from django.conf import settings


from farm_management.models import Fertilizer, Pesticide
from farm_management.constants import ERROR_PROCESSING
from farm_management.forms import get_generic_treatment_materials_form


class BaseTreatmentMaterialsListManagementView(LoginRequiredMixin, FormMixin, ListView):
    """Base for the list page of one treatment material type, with a form to add a new material.

    The page gets all materials of the type as JSON for its table, and the URL of the matching API list endpoint.
    Sign-in is required.
    """
    model = None
    template_name = 'farm_management/farm_materials/treatment_materials.html'
    context_object_name = 'objects'
    success_url = None
    asset_base_url = None
    form_class = None  # Form for creating/editing FarmAsset instances
    datatable_fields = ['name', 'active_substance', 'targeted_towards']

    def get_asset_base_api_url(self):
        """Returns the URL of the API list endpoint for the model."""
        asset_base_api_url = reverse_lazy(f'{self.model._meta.model_name}-list',
                                          kwargs={'version': settings.SHORT_API_VERSION})
        return asset_base_api_url

    def pre_serialize_query_set(self):
        """Returns the materials for the table: the list's queryset, unchanged."""
        queryset = self.get_queryset()
        return queryset

    def get_context_data(self, **kwargs):
        """Adds the materials as JSON, the add form, the table settings and the API URL to the page context."""
        context = ListView.get_context_data(self, **kwargs)

        context['data_json'] = serialize('json', self.pre_serialize_query_set())

        form = self.get_form()

        context['form'] = form
        context['row_id_field'] = 'pk'  # Use 'pk' as the unique identifier
        context['asset_base_url'] = self.asset_base_url
        context['asset_base_api_url'] = self.get_asset_base_api_url()
        context['table_id'] = f'{self.model.__name__}Table'
        context['datatable_fields'] = self.datatable_fields
        context['model_name'] = self.model._meta.verbose_name
        context['id_edit'] = False

        return context

    def post(self, request, *_args, **_kwargs):
        """Saves a new material from the form and redirects to success_url with a success message.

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


class BaseTreatmentMaterialUpdateView(LoginRequiredMixin, UpdateView):
    """Base for the page that edits one treatment material; sign-in is required and saving redirects to success_url."""
    model = None
    form_class = None
    template_name = 'farm_management/farm_materials/treatment_materials.html'
    success_url = None

    def get_context_data(self, **kwargs):
        """Adds the edit flag, the list page URL and the model's display name to the page context."""
        context = super().get_context_data(**kwargs)
        context['is_edit'] = True
        context['asset_base_url'] = self.success_url
        context['model_name'] = self.model._meta.verbose_name
        return context


class FertilizerUpdateView(BaseTreatmentMaterialUpdateView):
    """Edit page for one fertiliser; saving returns to the fertilisers list."""
    model = Fertilizer
    form_class = get_generic_treatment_materials_form(Fertilizer)
    success_url = reverse_lazy('fertilizers')


class FertilizerListView(BaseTreatmentMaterialsListManagementView):
    """List page for fertilisers, with a form to add one.

    The table shows name, active substance, nutrient concentration and target.
    """
    model = Fertilizer
    success_url = reverse_lazy('fertilizers')
    asset_base_url = reverse_lazy('fertilizers')
    form_class = get_generic_treatment_materials_form(Fertilizer)
    datatable_fields = ['name', 'active_substance', 'nutrient_concentration', 'targeted_towards']


class PesticideUpdateView(BaseTreatmentMaterialUpdateView):
    """Edit page for one pesticide; saving returns to the pesticides list."""
    model = Pesticide
    form_class = get_generic_treatment_materials_form(Pesticide)
    success_url = reverse_lazy('pesticides')


class PesticideListView(BaseTreatmentMaterialsListManagementView):
    """List page for pesticides, with a form to add one.

    The table shows name, active substance, pre-harvest interval and target.
    """
    model = Pesticide
    success_url = reverse_lazy('pesticides')
    asset_base_url = reverse_lazy('pesticides')
    form_class = get_generic_treatment_materials_form(Pesticide)
    datatable_fields = ['name', 'active_substance', 'preharvest_interval', 'targeted_towards']

