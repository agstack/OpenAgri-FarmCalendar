"""Form widgets of the activity pages: the nested activities list and the compost materials editor."""

import json

from django import forms
from django.utils.safestring import mark_safe
from django.template.loader import render_to_string
from django.urls import reverse



class ReadOnlyNestedActivitiesWidget(forms.Widget):
    """Shows the nested activities of an activity as a read-only list of links to their edit pages."""
    def render(self, name, value, attrs=None, renderer=None):  # noqa: ARG002 - Django calls render(..., attrs=..., renderer=...); Django calls render(name=..., value=...)
        """Returns the selected activities as a Bootstrap list of links, or "No nested activities" when empty."""
        # Check if there are any nested activities
        if value:
            actual_value = self.choices.queryset.filter(pk__in=value)
            # Create a Bootstrap-styled list with links
            list_items = [
                f'<li class="list-group-item">'
                f'<a href="{reverse("calendar_activity_edit", kwargs={"pk": act.pk})}" class="text-decoration-none">'
                f'{act}</a></li>'
                for act in actual_value  # Assuming `value` is a queryset of nested activities
            ]

            # Wrap the list items in a Bootstrap unordered list
            return mark_safe(
                f'<ul class="list-group">{"" .join(list_items)}</ul>'
            )
        return mark_safe("<p>No nested activities</p>")


class CompostMaterialsWidget(forms.widgets.Widget):
    """Editor for compost materials: rows of name, quantity and unit, kept as JSON in a hidden input."""
    template_name = "farm_activities/widgets/compost_materials_widgets.html"

    def __init__(self, attrs=None):
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        """Gives the template the field name, the value as JSON text and the HTML attributes.

        A missing value, or text that is not valid JSON, becomes an empty list.
        """
        if value is None:
            value = []
        elif isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                value = []

        return {
            "widget": {
                "name": name,
                "value": json.dumps(value),
                "attrs": self.build_attrs(attrs),
            }
        }
    def render(self, name, value, attrs=None, renderer=None):  # noqa: ARG002 - Django calls render(..., attrs=..., renderer=...)
        """Renders the widget template with the value as JSON text; a missing or invalid value becomes an empty list."""
        if value is None:
            value = []
        elif isinstance(value, str):
            try:
                value = json.loads(value)
                if value is None:
                    value = []
            except json.JSONDecodeError:
                value = []

        context = {
            "widget": {"name": name, "value": json.dumps(value)},
        }

        return mark_safe(render_to_string(self.template_name, context))
