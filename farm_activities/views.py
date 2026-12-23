"""Web pages of the farm calendar: the calendar, registering and editing activities, activity types."""

import uuid
import json

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import CharField
from django.db.models.functions import Concat
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import ListView, UpdateView
from django.views import View

from .models import (
    FarmCalendarActivity,
    FarmCalendarActivityType,
)
from .forms import (
    FarmCalendarActivityTypeSelectionForm,
    FarmCalendarActivityTypeForm,
    get_generic_farm_calendar_activity_form,
)

class CalendarView(LoginRequiredMixin, View):
    """The calendar page, at the root of the site (URL name calendar)."""
    template_name = 'calendar.html'
    def get(self, request):
        """Shows the calendar; the page loads its activities from the calendar_activity_list feed."""
        return render(request, self.template_name, {
            'activity_types': FarmCalendarActivityType.objects.order_by('name'),
        })


class FarmCalendarActivityTypeListView(LoginRequiredMixin, ListView):
    """The activity types page (activity-types/): a table of all types, with edit and delete buttons."""
    model = FarmCalendarActivityType
    template_name = "farm_activities/activities/activity_types.html"
    context_object_name = 'objects'
    asset_base_url = reverse_lazy('list_activity_type')
    datatable_fields = ['name', ]

    def get_asset_base_api_url(self):
        """Returns the URL of the activity type list in the REST API; the table adds an ID to it to delete a type."""
        asset_base_api_url = reverse_lazy(f'{self.model._meta.model_name}-list',
                                          kwargs={'version': settings.SHORT_API_VERSION})
        return asset_base_api_url

    def pre_serialize_query_set(self):
        """Returns every activity type as its primary key and its field values as text, for the table."""
        queryset = self.get_queryset()

        annotated_data = []
        for obj in queryset:
            fields = {field.name: str(getattr(obj, field.name)) for field in obj._meta.fields}
            annotated_data.append({
                'pk': str(obj.pk),
                'fields': fields,
            })
        return annotated_data

    def get_context_data(self, **kwargs):
        """Adds what the table needs: the data as JSON, the columns, the edit and API URLs and the model name.

        An empty FarmCalendarActivityTypeForm is passed as well; the table takes its column titles from it.
        """
        context = ListView.get_context_data(self, **kwargs)
        form = FarmCalendarActivityTypeForm()

        context['data_form'] = form
        context['data_json'] = json.dumps(list(self.pre_serialize_query_set()))
        context['row_id_field'] = 'pk'  # Use 'pk' as the unique identifier
        context['asset_base_url'] = self.asset_base_url
        context['asset_base_api_url'] = self.get_asset_base_api_url()
        context['table_id'] = f'{self.model.__name__}Table'
        context['datatable_fields'] = self.datatable_fields
        context['model_name'] = self.model._meta.verbose_name
        context['id_edit'] = False
        return context

    def render_to_response(self, context, **response_kwargs):
        """Renders the page as ListView does; the override changes nothing."""
        return super().render_to_response(context, **response_kwargs)



class FarmCalendarActivityTypeCreateView(LoginRequiredMixin, View):
    """The page for adding an activity type (activity-type/create/)."""
    def get(self, request):
        """Shows an empty activity type form."""
        form = FarmCalendarActivityTypeForm()
        return render(request, 'farm_activities/activities/activity_type_form.html', {'form': form})

    def post(self, request):
        """Saves the new activity type and redirects to the calendar, or shows the form again with its errors."""
        form = FarmCalendarActivityTypeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('calendar')
        return render(request, 'farm_activities/activities/activity_type_form.html', {'form': form})

class FarmCalendarActivityTypeEditView(LoginRequiredMixin, UpdateView):
    """The page for editing an activity type (activity-types/<id>/); after saving it goes to the calendar."""
    model = FarmCalendarActivityType
    form_class = FarmCalendarActivityTypeForm
    template_name = 'farm_activities/activities/activity_type_form.html'
    success_url = reverse_lazy('calendar')

    def get_context_data(self, **kwargs):
        """Adds is_edit, which tells the template this is an edit."""
        context = super().get_context_data(**kwargs)
        context['is_edit'] = True
        return context


class PreRegisterCalendarActivityView(LoginRequiredMixin, View):
    """First step of registering an activity (register-activity/select-type): choosing its type."""
    template_name = 'farm_activities/activities/pre_activity_form.html'
    def get(self, request):
        """Shows the activity type drop-down."""
        form = FarmCalendarActivityTypeSelectionForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        """Redirects to the registration form of the chosen type, or shows the drop-down again with its errors."""
        form = FarmCalendarActivityTypeSelectionForm(request.POST)
        if form.is_valid():
            cleaned_data = form.cleaned_data
            return redirect('create_calendar_activity', activity_type=cleaned_data['activity_type'].name)
        return render(request, self.template_name, {'form': form})


class FarmCalendarActivityCreateByTypeView(LoginRequiredMixin, View):
    """The form for registering an activity of a given type (register-activity/<type name>)."""
    template_name = 'farm_activities/activities/activity_form.html'

    def get(self, request, activity_type):
        """Shows the form of the type, with the type and title filled in.

        An unknown type name redirects to the type selection page.
        """
        GenericActivityForm = get_generic_farm_calendar_activity_form(activity_type=activity_type)
        if GenericActivityForm is None:
            return redirect('pre_register_calendar_activity')
        activity_type_instance = FarmCalendarActivityType.objects.get(name=activity_type)
        form = GenericActivityForm(
            initial={'activity_type': activity_type_instance, 'title': activity_type_instance.name})
        return render(request, self.template_name, {'form': form})

    def post(self, request, activity_type):
        """Saves the new activity and redirects to the calendar, or shows the form again with its errors."""
        GenericActivityForm = get_generic_farm_calendar_activity_form(activity_type=activity_type)
        form = GenericActivityForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('calendar')
        return render(request, self.template_name, {'form': form})


class FarmCalendarActivityListView(LoginRequiredMixin, View):
    """The feed of activities that the calendar page loads (activities/)."""
    def get(self, _request):
        """Returns every activity as JSON: title, start, end, details, its type's colours and its edit page URL."""
        activities = FarmCalendarActivity.objects.select_related('activity_type').all()
        # ?activity_type=<id> keeps one type's activities (the page's drop-down); anything else keeps them all.
        wanted = _request.GET.get('activity_type', '').strip()
        if wanted:
            try:
                activities = activities.filter(activity_type_id=uuid.UUID(wanted))
            except ValueError:
                pass
        activities_json_data = []
        for activity in activities:
            end_time = activity.end_datetime.isoformat() if activity.end_datetime else None
            activities_json_data.append({
                'title': activity.title,
                'start': activity.start_datetime.isoformat(),
                'end': end_time,
                'details': activity.details,
                'backgroundColor': activity.activity_type.background_color,
                'borderColor': activity.activity_type.border_color,
                'textColor': activity.activity_type.text_color,
                'detail_url': reverse('calendar_activity_edit', kwargs={'pk': activity.pk})
            })
        return JsonResponse(activities_json_data, safe=False)


class FarmCalendarActivityEdit(LoginRequiredMixin, View):
    """The page for viewing and editing an activity (activities/<id>/), with the form of its activity type."""
    template_name = 'farm_activities/activities/activity_form.html'

    def get_specific_activity_object_and_form(self, pk):
        """Returns the activity, loaded as the model of its type's form, and that form class; 404 if not found."""
        base_object = get_object_or_404(FarmCalendarActivity, pk=pk)
        GenericActivityForm = get_generic_farm_calendar_activity_form(activity_type=base_object.activity_type.name)
        main_object = get_object_or_404(
            GenericActivityForm.Meta.model.objects.prefetch_related('activity_type', 'nested_activities'), pk=pk)
        return main_object, GenericActivityForm

    def get_asset_delete_api_url(self, model_name, pk):
        """Returns the REST API URL of the activity, which the page's Delete button calls."""
        asset_base_api_url = reverse_lazy(
            f'{model_name}-detail',
            kwargs={'version': settings.SHORT_API_VERSION, 'pk':pk}
        )
        return asset_base_api_url

    def get(self, request, pk):
        """Shows the activity in its form, with a Delete button."""
        main_object, GenericActivityForm = self.get_specific_activity_object_and_form(pk)
        form = GenericActivityForm(instance=main_object)
        delete_url = self.get_asset_delete_api_url(main_object._meta.model_name, pk)
        context = {
            'form': form,
            'is_edit': True,
            'delete_url': delete_url
        }
        return render(request, self.template_name, context=context)

    def post(self, request, pk):
        """Saves the changes and redirects to the calendar; an invalid form is shown again with its errors."""
        main_object, GenericActivityForm = self.get_specific_activity_object_and_form(pk)
        form = GenericActivityForm(request.POST, instance=main_object)
        if form.is_valid():
            form.save()
            return redirect('calendar')
        delete_url = self.get_asset_delete_api_url(main_object._meta.model_name, pk)
        context = {
            'form': form,
            'is_edit': True,
            'delete_url': delete_url
        }
        return render(request, self.template_name, context=context)


class FarmCalendarActivityAutocomplete(LoginRequiredMixin, View):
    """Activity search for the "Part of Activity" field of the activity form (activities-autocomplete/).

    Sign-in is required, as for the other views here.
    """
    def get(self, request, *_args, **_kwargs):
        """Returns, as JSON, the ID and text of the activities whose title and start contain every word of term.

        An empty or missing term gives an empty list.
        """
        search_term = request.GET.get('term', '')

        if search_term:

            search_parts = search_term.split()

            # Annotate by concatenating the title and start_datetime
            annotated_qs = FarmCalendarActivity.objects.annotate(
                activity_str=Concat('title', 'start_datetime', output_field=CharField())
            )

            filtered_qs = None
            for part in search_parts:
                if filtered_qs is None:
                    filtered_qs = annotated_qs.filter(activity_str__icontains=part)
                else:
                    filtered_qs = filtered_qs.filter(activity_str__icontains=part)


            qs_values = filtered_qs.values('pk', 'title', 'start_datetime')
            objs = [
                {
                    'pk': activity['pk'],
                    'activity': str(FarmCalendarActivity(**activity))
                }
                for activity in qs_values
            ]

            return JsonResponse(objs, safe=False)

        return JsonResponse([], safe=False)
