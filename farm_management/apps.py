"""App configuration for the farm management app."""

from django.apps import AppConfig


class FarmManagementConfig(AppConfig):
    """Django app configuration for farm_management, with BigAutoField for automatic primary keys."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'farm_management'

