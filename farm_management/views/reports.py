"""The page that requests a report from the Reporting service."""

from urllib.parse import urlencode
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.views.generic.base import TemplateView
from farm_calendar.utils.jwt_utils import get_token_from_jwt_request



class PrepareReportView(LoginRequiredMixin, TemplateView):
    """Page from which the browser asks the Reporting service for a livestock, irrigation or composting report.

    The page starts the report and downloads the PDF when it is ready. Sign-in is required (the mixin comes first, so it
    runs before the page).
    """
    template_name = "farm_management/reports/prepare_report.html"

    REPORT_TYPE = {
        'livestock': _('Livestock'),
        'irrigation': _('Irrigation'),
        'composting': _('Composting'),
    }

    def get_context_data(self, **kwargs):
        """Adds the report type's display name, the Reporting service URLs and the user's access token to the context.

        An unknown report type gives a 404.
        """
        context = super().get_context_data(**kwargs)
        if kwargs.get('report_type') not in self.REPORT_TYPE:
            raise Http404('Unknown report type')
        readable_report_type = self.REPORT_TYPE[kwargs.get('report_type')]
        report_endpoint = settings.REPORTING_ENDPOINTS.get(kwargs.get('report_type'))
        report_result_base_endpoint = settings.REPORTING_ENDPOINTS.get('report_result_base')
        context['readable_report_type'] = readable_report_type
        context['report_endpoint'] = report_endpoint
        # A compost report over every operation needs the activity type named; the other reports need nothing.
        context['report_query'] = (
            urlencode({'calendar_activity_type': settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['compost_operation']['name']})
            if kwargs.get('report_type') == 'composting' else ''
        )
        context['report_result_base_endpoint'] = report_result_base_endpoint
        token = get_token_from_jwt_request(self.request)
        context['access_token'] = token
        return context

