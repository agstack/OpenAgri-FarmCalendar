"""Template tags for the Farm Calendar pages."""

from django import template
from django.conf import settings

register = template.Library()

@register.simple_tag
def get_setting(name):
    """Returns the Django setting with the given name, or None when it is not defined."""
    return getattr(settings, name, None)
