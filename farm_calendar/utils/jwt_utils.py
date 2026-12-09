"""Helpers for reading the GateKeeper JWT from a request and decoding it."""

from django.conf import settings

import jwt
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError

def decode_jwt(token):
    """Checks and decodes a JWT with JWT_SIGNING_KEY and JWT_ALG; returns its claims, or None if invalid or expired."""
    try:
        decoded_token = jwt.decode(token, settings.JWT_SIGNING_KEY, algorithms=[settings.JWT_ALG])
        return decoded_token
    except ExpiredSignatureError:
        return None  # Token has expired
    except InvalidTokenError:
        return None  # Invalid token

def get_token_from_header(request):
    """Returns the token from an "Authorization: Bearer <token>" header, or None without that header."""
    auth_header = request.headers.get('Authorization')
    token = None
    if auth_header is not None:
        token = auth_header.split(" ")[1]  # Assumes 'Bearer <token>'
    return token

def get_token_from_cookie(request):
    """Returns the token from the JWT_COOKIE_NAME cookie (OpenAgriAuth by default), or None."""
    token = request.COOKIES.get(settings.JWT_COOKIE_NAME)
    return token

def get_user_id_from_token(token):
    """Returns the user ID claim (JWT_USER_ID_FIELD) of a valid token, or None if it is invalid or expired."""
    decoded_token = decode_jwt(token)
    if decoded_token:
        return decoded_token.get(settings.JWT_USER_ID_FIELD)


def get_token_from_jwt_request(request):
    """Returns the request's token: from the Authorization header when there is one, otherwise from the cookie."""
    auth_header = request.headers.get('Authorization')
    token = None
    if auth_header is not None:
        token = auth_header.split(" ")[1]  # Assumes 'Bearer <token>'
    else:
        token = get_token_from_cookie(request)
    return token


def get_user_id_from_jwt_request(request):
    """Returns the user ID from the request's token (header first, then cookie), or None without a valid token."""
    auth_header = request.headers.get('Authorization')
    decoded_token = None
    if auth_header is not None:
        token = auth_header.split(" ")[1]  # Assumes 'Bearer <token>'
        decoded_token = decode_jwt(token)
    else:
        cookie_token = get_token_from_cookie(request)
        if cookie_token is not None:
            decoded_token = decode_jwt(cookie_token)
    if decoded_token:
        return decoded_token.get(settings.JWT_USER_ID_FIELD)
    return None
