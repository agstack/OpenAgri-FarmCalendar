"""Middleware that signs in the user of the request's JWT."""

from django.contrib.auth import authenticate

from farm_calendar.utils.jwt_utils import get_token_from_jwt_request

class JWTAuthenticationMiddleware:
    """Sets request.user from the JWT in the Authorization header or the sign-in cookie, on every request.

    Without a token, or with one that gives no user, request.user stays as Django's session middleware set it.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        """Puts the token's user, if any, on the request, then passes the request on."""
        token = get_token_from_jwt_request(request)
        user = authenticate(request, token=token)
        if user:
            request.user = user

        response = self.get_response(request)
        return response
