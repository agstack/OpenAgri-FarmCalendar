"""Base forms for calendar activities and activity types."""

from django import forms
from django.utils.translation import gettext_lazy as _

from dal import autocomplete

from ..models import FarmCalendarActivityType, FarmCalendarActivity, Observation, Alert
from .widgets import ReadOnlyNestedActivitiesWidget


class FarmCalendarActivityTypeSelectionForm(forms.Form):
    """The activity type drop-down on the first page of registering an activity."""
    activity_type = forms.ModelChoiceField(
        queryset=FarmCalendarActivityType.objects.all(),
        empty_label="Select Activity Type",
        required=True,
        label="Activity Type",
    )


class FarmCalendarActivityTypeForm(forms.ModelForm):
    """Adds or edits an activity type: its name, category and three colours, with colour pickers."""
    class Meta:
        """The model the form edits and the fields it shows."""
        model = FarmCalendarActivityType
        fields = ["name", "category","background_color", "border_color", "text_color"]
        widgets = {
            "background_color": forms.TextInput(attrs={"class": "color-picker"}),
            "border_color": forms.TextInput(attrs={"class": "color-picker"}),
            "text_color": forms.TextInput(attrs={"class": "color-picker"}),
        }


class FarmCalendarActivityForm(forms.ModelForm):
    """Base form of the register and edit activity pages: every field but the ID and parent activity.

    The activity type is a hidden field. Used as it is for custom types in the activity category.
    """
    class Meta:
        """The model the form edits and the fields it shows."""
        model = FarmCalendarActivity
        fields = '__all__'
        exclude = [
            'id',
            'parent_activity',
        ]
        widgets = {
            # The value is rendered in the form the browser's input takes (it ignores any other); it is in UTC,
            # and the page's script shows it in the person's local time and sends the local time back with its
            # offset, so an activity typed for 10:00 is stored, and shown again, at 10:00 local.
            "start_datetime": forms.DateTimeInput(attrs={"type": "datetime-local"}, format='%Y-%m-%dT%H:%M'),
            "end_datetime": forms.DateTimeInput(attrs={"type": "datetime-local"}, format='%Y-%m-%dT%H:%M'),
            "activity_type": forms.HiddenInput(),
        }


class ParentActivityForm(FarmCalendarActivityForm):
    """Activity form that, when editing, also lists the activities nested under this one as read-only links."""
    nested_activities = forms.ModelMultipleChoiceField(
        queryset=FarmCalendarActivity.objects.none(),
        required=False,
        label="Nested Activities",
        widget=ReadOnlyNestedActivitiesWidget(),
    )
    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            self.fields['nested_activities'].queryset = self.instance.nested_activities.all()
            self.initial['nested_activities'] = self.instance.nested_activities.all()


class NestedActivityForm(FarmCalendarActivityForm):
    """Activity form with a "Part of Activity" field, to link the activity to a parent activity found by search."""
    parent_activity = forms.ModelChoiceField(
        queryset=FarmCalendarActivity.objects.all(),
        required=False,
        widget=autocomplete.ModelSelect2(url='activities-autocomplete', attrs={'class': 'select2'}),
        label="Part of Activity"
    )

    class Meta(FarmCalendarActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        _parent_exc = FarmCalendarActivityForm.Meta.exclude.copy()
        if 'parent_activity' in _parent_exc:
            _parent_exc.remove('parent_activity')
        exclude = _parent_exc

class ObservationForm(NestedActivityForm):
    """Form for an observation, which can be part of another activity; no responsible agent or machinery.

    Used as it is for custom types in the observation category.
    """
    class Meta(NestedActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = Observation
        _parent_exc = NestedActivityForm.Meta.exclude.copy()
        if 'parent_activity' in _parent_exc:
            _parent_exc.remove('parent_activity')
        exclude = _parent_exc + ['responsible_agent', 'agricultural_machinery']


class AlertForm(NestedActivityForm):
    """Form for an alert, linked to its observation through the "Related Observation" field.

    When editing, it shows that observation's value, unit and observed property in disabled fields. It has no
    responsible agent or machinery fields. Used for the types in the alert category.
    """
    value = forms.CharField(required=False,
                widget=forms.TextInput(attrs={'disabled': 'disabled'}))
    value_unit = forms.CharField(required=False,
                widget=forms.TextInput(attrs={'disabled': 'disabled'}))
    observed_property = forms.CharField(required=False,
                widget=forms.TextInput(attrs={'disabled': 'disabled'}))

    class Meta(NestedActivityForm.Meta):
        """The model the form edits and the fields it shows."""
        model = Alert
        _parent_exc = NestedActivityForm.Meta.exclude.copy()
        _parent_exc.append('responsible_agent')
        _parent_exc.append('agricultural_machinery')
        exclude = _parent_exc

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['parent_activity'].label = _("Related Observation")
        if self.instance and self.instance.pk and self.instance.parent_activity:
            try:
                parent_observation = self.instance.parent_activity.observation
                if self.instance.parent_activity:
                    self.fields['value'].initial = parent_observation.value
                    self.fields['value_unit'].initial = parent_observation.value_unit
                    self.fields['observed_property'].initial = parent_observation.observed_property
            except Observation.DoesNotExist:
                pass
