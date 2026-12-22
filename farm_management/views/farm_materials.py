"""Pages for listing, adding and editing fertilisers and pesticides, and the two searches over them.

The catalogues hold tens of thousands of entries, so the list pages don't embed them: the table asks
the table view for one page at a time, and the activity forms ask the autocomplete views for matches.
"""


from django.core.serializers import serialize
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.views.generic.list import ListView
from django.views.generic.edit import FormMixin, UpdateView
from django.conf import settings

from dal import autocomplete

from farm_management.models import Fertilizer, Pesticide
from farm_management.constants import ERROR_PROCESSING
from farm_management.forms import get_generic_treatment_materials_form


# Matched, case-insensitively, by the table's search box and the activity forms' searches.
MATERIAL_SEARCH_FIELDS = ('name', 'active_substance', 'targeted_towards')


def search_materials(queryset, term):
    """The materials whose name, active substance or target contains every word of the term."""
    for word in term.split():
        queryset = queryset.filter(Q(name__icontains=word) | Q(active_substance__icontains=word)
                                   | Q(targeted_towards__icontains=word))
    return queryset


class BaseTreatmentMaterialsListManagementView(LoginRequiredMixin, FormMixin, ListView):
    """Base for the list page of one treatment material type, with a form to add a new material.

    The page gets the URL its table reads pages from and the URL of the matching API list endpoint.
    Sign-in is required.
    """
    model = None
    template_name = 'farm_management/farm_materials/treatment_materials.html'
    context_object_name = 'objects'
    success_url = None
    asset_base_url = None
    table_url = None  # where the table reads its rows (TreatmentMaterialTableView)
    form_class = None  # Form for creating/editing FarmAsset instances
    datatable_fields = ['name', 'active_substance', 'targeted_towards']

    def get_asset_base_api_url(self):
        """Returns the URL of the API list endpoint for the model."""
        asset_base_api_url = reverse_lazy(f'{self.model._meta.model_name}-list',
                                          kwargs={'version': settings.SHORT_API_VERSION})
        return asset_base_api_url

    def get_queryset(self):
        """Nothing: the rows reach the page through the table view, a page at a time."""
        return self.model.objects.none()

    def get_context_data(self, **kwargs):
        """Adds the add form, the table settings, the table's data URL and the API URL to the page context."""
        context = ListView.get_context_data(self, **kwargs)

        form = self.get_form()

        context['form'] = form
        context['row_id_field'] = 'pk'  # Use 'pk' as the unique identifier
        context['asset_base_url'] = self.asset_base_url
        context['asset_base_api_url'] = self.get_asset_base_api_url()
        context['data_url'] = self.table_url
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
    table_url = reverse_lazy('fertilizers_table')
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
    table_url = reverse_lazy('pesticides_table')
    form_class = get_generic_treatment_materials_form(Pesticide)
    datatable_fields = ['name', 'active_substance', 'preharvest_interval', 'targeted_towards']


class TreatmentMaterialTableView(LoginRequiredMixin, View):
    """One page of a material catalogue for the list page's table (DataTables' server-side protocol).

    Reads draw, start, length, search[value] and the ordered column from the query string and answers
    {draw, recordsTotal, recordsFiltered, data}, each row in the shape the page's table was built on:
    {pk, fields: {...}}. Sign-in is required.
    """
    model = None
    fields = ()
    max_length = 500

    def get(self, request, *_args, **_kwargs):
        """Returns the rows of one page, filtered by the search term and ordered as asked."""
        params = request.GET

        def number(name, default, lowest=0):
            try:
                return max(lowest, int(params.get(name, default)))
            except (TypeError, ValueError):
                return default

        queryset = self.model.objects.all()
        total = queryset.count()
        term = params.get('search[value]', '').strip()
        if term:
            queryset = search_materials(queryset, term)
        filtered = queryset.count() if term else total

        # The table sends the ordered column's index; its data key is "fields.<name>".
        column = params.get(f'columns[{params.get("order[0][column]", "")}][data]', '')
        field = column.removeprefix('fields.')
        if field in self.fields:
            queryset = queryset.order_by(('-' if params.get('order[0][dir]') == 'desc' else '') + field, 'pk')
        else:
            queryset = queryset.order_by('name', 'pk')

        start = number('start', 0)
        length = min(number('length', 50, 1), self.max_length)
        rows = serialize('python', queryset[start:start + length], fields=list(self.fields) + ['status'])
        return JsonResponse({
            'draw': number('draw', 0),
            'recordsTotal': total,
            'recordsFiltered': filtered,
            'data': [{'pk': str(row['pk']), 'fields': row['fields']} for row in rows],
        })


class FertilizerTableView(TreatmentMaterialTableView):
    """The fertilisers, a page at a time, for the fertilisers page's table."""
    model = Fertilizer
    fields = ('name', 'active_substance', 'nutrient_concentration', 'targeted_towards')


class PesticideTableView(TreatmentMaterialTableView):
    """The pesticides, a page at a time, for the pesticides page's table."""
    model = Pesticide
    fields = ('name', 'active_substance', 'preharvest_interval', 'targeted_towards')


class TreatmentMaterialAutocomplete(LoginRequiredMixin, autocomplete.Select2QuerySetView):
    """Search over a material catalogue for the activity forms' fertiliser and pesticide fields.

    Answers Select2's format: {results: [{id, text}], pagination: {more}}, 30 matches a page, ordered by
    name; every word of the term must appear in the name, active substance or target. Sign-in is required.
    """
    model = None
    paginate_by = 30

    def get_queryset(self):
        """The materials matching the search term, or all of them without one, by name."""
        return search_materials(self.model.objects.all(), self.q or '').order_by('name', 'pk')


class FertilizerAutocomplete(TreatmentMaterialAutocomplete):
    """The fertiliser search of the fertilisation form."""
    model = Fertilizer


class PesticideAutocomplete(TreatmentMaterialAutocomplete):
    """The pesticide search of the crop protection and spraying recommendation forms."""
    model = Pesticide

