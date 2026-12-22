"""Authentication with a GateKeeper JWT, for the web pages (Django) and the REST API (REST framework)."""

import logging

from django.conf import settings
from django.db import DatabaseError
from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from farm_calendar.utils.jwt_utils import get_user_id_from_token, get_token_from_jwt_request


logger = logging.getLogger(__name__)


class CustomJWTAuthenticationBackend(BaseBackend):
    """Django authentication backend that finds the user of a GateKeeper JWT.

    The token's user ID is matched to the local user whose JWT_LOCAL_USER_ID_FIELD (username by default) has
    that value; when there is none and AUTO_CREATE_AUTH_USER is on (the default), the user is created.
    """
    def authenticate(self, _request, token, **_kwargs):
        """Returns the local user of the token.

        Returns None when the token is missing, invalid or expired, has no user ID, or no local user is found or
        created.
        """
        user_id = get_user_id_from_token(token)
        if not user_id:
            return None

        user = self.get_user(user_id)
        if user is not None:
            return user

    def get_user(self, user_id):
        """Returns the local user with this user ID, creating it when AUTO_CREATE_AUTH_USER allows.

        A created user gets the e-mail <user ID>@farm.calendar and no usable password. Returns None when the user
        doesn't exist and isn't created, or when saving it fails (the error is logged).
        """
        User = get_user_model()
        lookup = {settings.JWT_LOCAL_USER_ID_FIELD: user_id}
        if not settings.AUTO_CREATE_AUTH_USER:
            return User.objects.filter(**lookup).first()
        # get_or_create: a new user's first page load sends several requests at once, and the second to find no
        # user must get the one the first created, not a duplicate-key error.
        try:
            user, _ = User.objects.get_or_create(
                **lookup, defaults={'email': f'{user_id}@farm.calendar', 'password': make_password(None)})
        except DatabaseError:
            logger.exception("Couldn't save the new local user %s", user_id)
            return None
        return user


class CustomJWTAuthentication(BaseAuthentication):
    """REST framework authentication with a GateKeeper JWT.

    The token comes from the Authorization header ("Bearer <token>") or, without that header, from the
    JWT_COOKIE_NAME cookie.
    """
    def authenticate(self, request):
        """Returns (user, None) for a token that gives a user; with no token, None, so the next class can try.

        A token that gives no user (invalid, expired or unknown) is refused with AuthenticationFailed.
        """
        token = get_token_from_jwt_request(request)
        if not token:
            return None  # No authentication token, let other authenticators try
        user = authenticate(request, token=token)
        if user is None:
            raise AuthenticationFailed('Invalid or expired token')

        return (user, None)
