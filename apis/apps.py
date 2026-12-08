"""App configuration of the API app."""

from django.apps import AppConfig


class ApisConfig(AppConfig):
    """Django app configuration for apis, the app that serves the REST API."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apis'
