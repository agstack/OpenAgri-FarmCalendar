"""Helper for reading required environment variables."""

import os
from django.core.exceptions import ImproperlyConfigured


def get_env_var(var_name):
    """Returns the value of an environment variable, raising ImproperlyConfigured when it is not set."""
    try:
        return os.environ[var_name]
    except KeyError as e:
        raise ImproperlyConfigured(f'"{var_name}" was not set as an env variable.') from e
