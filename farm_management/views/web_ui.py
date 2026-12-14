"""Start page, sign-in and sign-out views of the web interface."""

import datetime
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render, redirect

import requests

from farm_calendar.utils.jwt_utils import decode_jwt, get_token_from_jwt_request

# Seconds to wait for GateKeeper's sign-out before giving up.
GATEKEEPER_TIMEOUT_SECONDS = 30


def index_view(request):
    """Shows the start page."""
    return render(request, 'index.html')


def post_authentication(request):
    """Signs the user in with the token in the query string (the parameter named by POST_AUTH_TOKEN_ATTRIBUTE).

    A valid token is stored in the JWT cookie and the user is sent to LOGIN_REDIRECT_URL; otherwise the reply is 401
    Unauthorized.
    """
    auth_token = request.GET.get(settings.POST_AUTH_TOKEN_ATTRIBUTE, None)
    user = authenticate(request, token=auth_token)
    response = None
    if user is not None:
        next = settings.LOGIN_REDIRECT_URL
        response = redirect(f"{next}")
        # The cookie ends when the token does, and scripts in the page can't read it (only the server uses it).
        claims = decode_jwt(auth_token) or {}
        expires = (datetime.datetime.fromtimestamp(claims['exp'], tz=datetime.timezone.utc)
                   if isinstance(claims.get('exp'), (int, float)) else None)
        response.set_cookie(settings.JWT_COOKIE_NAME, auth_token, expires=expires, httponly=True, samesite='Lax',
                            secure=request.is_secure())
    else:
        response = HttpResponse('Unauthorized', status=401)
    return response


def login_view(request):
    """Sign-in page: redirects to GateKeeper's sign-in page when GATEKEEPER_LOGIN_URL is set.

    Otherwise a POST signs in with a local username and password and redirects to LOGIN_REDIRECT_URL; wrong credentials
    show an error message on the sign-in page.
    """
    if settings.GATEKEEPER_LOGIN_URL is not None:
        redirect_back_param = {'next': 'FarmCalendar'}
        url_with_param = f"{settings.GATEKEEPER_LOGIN_URL}?{urlencode(redirect_back_param)}"
        return redirect(url_with_param)
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next = settings.LOGIN_REDIRECT_URL
            return redirect(f"{next}")
        else:
            messages.error(request, 'Invalid username or password')
    return render(request, 'auth/login.html')


@login_required
def logout_view(request):
    """Signs the user out and go to the sign-in page.

    When GATEKEEPER_LOGOUT_API_URL is set, GateKeeper is asked to sign the token out too, and a failure there shows an
    error message. The JWT cookie is deleted.
    """
    response  = redirect('login')
    if settings.GATEKEEPER_LOGOUT_API_URL is not None:
        token = get_token_from_jwt_request(request)
        payload = {
            'refresh': token
        }
        req = requests.post(settings.GATEKEEPER_LOGOUT_API_URL, json=payload, timeout=GATEKEEPER_TIMEOUT_SECONDS)
        if req.status_code != 200:
            messages.error(request, 'Failed to logout current user at gatekeeper')
    response.delete_cookie(settings.JWT_COOKIE_NAME)
    logout(request)
    return response
