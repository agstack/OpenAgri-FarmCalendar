"""URL configuration for openagri_farm_calendar project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/

Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include, re_path
from django.views.decorators.http import require_GET
from django.views.static import serve


@require_GET
def version(request):
    """The commit this image was built from (OPENAGRI_COMMIT, set at build time), for the GateKeeper's version check.
    A plain view: not in the API schema, so not registered with the GateKeeper (it is asked at the internal address)."""
    return JsonResponse({"service": "farmcalendar", "commit": settings.OPENAGRI_COMMIT})


urlpatterns = [
    path('admin/', admin.site.urls),
    re_path(r'^version/?$', version, name='version'),

    path("", include("farm_management.urls")),
    path("", include("farm_activities.urls")),
    path("", include("apis.urls")),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
else:
    # Without debug mode Django doesn't serve static files itself. Serve the ones collected into
    # STATIC_ROOT when the image is built, so the service's own pages and the admin keep their styling.
    urlpatterns += [re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT})]
