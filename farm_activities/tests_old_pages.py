"""Fixes to Farm Calendar's own pages and bundled context (AgStack issues #131, #132, #139, #69, #73)."""
import datetime
import json

from django.conf import settings
from django.test import TestCase

from apis.tests_sign_in import signed_in_client
from farm_activities.models import FarmCalendarActivity, FarmCalendarActivityType, IrrigationOperation
from farm_management.forms import get_generic_farm_asset_form
from farm_management.management.commands.initial_setup import Command as InitialSetup
from farm_management.models import Farm, FarmAnimal, FarmParcel

UTC = datetime.timezone.utc


class ActivityFormTimesTests(TestCase):
    """#131: the form renders UTC in the input's own format and accepts a time sent with its offset."""

    def setUp(self):
        InitialSetup().setup_initial_data()
        parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=Farm.objects.create(name='Farm'), parcel_type='arable')
        self.activity = IrrigationOperation.objects.create(
            title='Watering', start_datetime=datetime.datetime(2026, 4, 20, 8, 0, tzinfo=UTC), parcel=parcel,
            applied_amount=10, applied_amount_unit='mm')
        self.client = signed_in_client()

    def test_the_edit_page_renders_the_time_in_the_inputs_format(self):
        page = self.client.get(f'/activities/{self.activity.id}/').content.decode()
        self.assertIn('<input type="datetime-local" name="start_datetime" value="2026-04-20T08:00"', page)

    def test_a_time_sent_with_its_offset_is_stored_as_that_instant(self):
        response = self.client.post(f'/activities/{self.activity.id}/', {
            'title': 'Watering', 'activity_type': self.activity.activity_type.pk, 'parcel': self.activity.parcel.pk,
            'applied_amount': '10', 'applied_amount_unit': 'mm', 'irrigation_system': 'sprinkler',
            'start_datetime': '2026-04-20T10:00:00.000Z', 'end_datetime': '2026-04-20T12:00:00+02:00'})
        self.assertEqual(response.status_code, 302, response.content[:300])
        self.activity.refresh_from_db()
        self.assertEqual(self.activity.start_datetime, datetime.datetime(2026, 4, 20, 10, 0, tzinfo=UTC))
        self.assertEqual(self.activity.end_datetime, datetime.datetime(2026, 4, 20, 10, 0, tzinfo=UTC))


class ReportPageTests(TestCase):
    """#132: the compost report over every operation names the activity type; the Reporting root ends with a slash."""

    def test_the_compost_report_names_its_activity_type_and_the_others_do_not(self):
        client = signed_in_client()
        composting = client.get('/reports/composting/')
        self.assertEqual(composting.status_code, 200)
        self.assertEqual(composting.context['report_query'], 'calendar_activity_type=Compost+Operation')
        self.assertIn('?calendar_activity_type=Compost+Operation', composting.content.decode())
        self.assertEqual(client.get('/reports/livestock/').context['report_query'], '')
        self.assertIn("+ reportUuid + '/'", composting.content.decode())

    def test_the_reporting_root_ends_with_one_slash(self):
        self.assertTrue(settings.REPORTING_API_ROOT.endswith('/'))
        self.assertFalse(settings.REPORTING_API_ROOT.endswith('//'))
        self.assertTrue(settings.REPORTING_ENDPOINTS['report_result_base'].endswith('/openagri-report/'))


class ContextTests(TestCase):
    """#139: the bundled OCSM context names real SOSA terms and types phenomenonTime as a date."""

    def test_sosa_terms_and_phenomenon_time(self):
        with open(settings.BASE_DIR / 'apis' / 'default_ocsm_context' / 'v0' / 'ocsm-profile-context.jsonld') as f:
            context = json.load(f)['@context']
        self.assertEqual(context['ObservedProperty']['@id'], 'http://www.w3.org/ns/sosa/ObservableProperty')
        self.assertEqual(context['FeautureOfInterest']['@id'], 'http://www.w3.org/ns/sosa/FeatureOfInterest')
        self.assertEqual(context['phenomenonTime']['@type'], 'http://www.w3.org/2001/XMLSchema#dateTime')
        self.assertNotIn('FeautureOfInterest', json.dumps({k: v['@id'] for k, v in context.items() if isinstance(v, dict) and '@id' in v}).replace('"FeautureOfInterest"', ''))


class AnimalPageTests(TestCase):
    """#69: a birth date without an hour, a species filter, 25 rows a page."""

    def test_the_birth_date_is_a_date_input_and_the_page_offers_a_species_filter(self):
        form = get_generic_farm_asset_form(FarmAnimal)()
        self.assertEqual(form.fields['birth_date'].widget.input_type, 'date')
        page = signed_in_client().get('/farm-animals/')
        self.assertEqual(page.context['filter_field'], 'species')
        self.assertIn('id="assetsDatatableFilter"', page.content.decode())
        self.assertIn("c.data === 'fields.species'", page.content.decode())
        self.assertIn('pageLength: 25', page.content.decode())

    def test_a_birth_date_typed_as_a_day_is_accepted(self):
        parcel = FarmParcel.objects.create(identifier='P', farm=Farm.objects.create(name='Farm'), parcel_type='pasture')
        form = get_generic_farm_asset_form(FarmAnimal)(data={'name': 'Bella', 'species': 'Cattle', 'parcel': parcel.pk,
                                                            'birth_date': '2024-07-13', 'sex': 0, 'status': 1})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['birth_date'].date(), datetime.date(2024, 7, 13))


class CalendarFilterTests(TestCase):
    """#73: the calendar page offers the activity types and its feed keeps one type when asked."""

    def setUp(self):
        self.watering = FarmCalendarActivityType.objects.create(name='Watering')
        self.pruning = FarmCalendarActivityType.objects.create(name='Pruning')
        for kind, title in ((self.watering, 'Morning watering'), (self.pruning, 'Winter pruning')):
            FarmCalendarActivity.objects.create(title=title, activity_type=kind,
                                                start_datetime=datetime.datetime(2026, 2, 1, 9, tzinfo=UTC))
        self.client = signed_in_client()

    def test_the_page_lists_the_types_and_the_feed_filters_by_one(self):
        page = self.client.get('/').content.decode()
        self.assertIn('id="activityTypeFilter"', page)
        self.assertIn(f'value="{self.pruning.pk}"', page)
        def titles(query):
            return sorted(a['title'] for a in self.client.get('/activities/' + query).json())

        self.assertEqual(titles(''), ['Morning watering', 'Winter pruning'])
        self.assertEqual(titles(f'?activity_type={self.pruning.pk}'), ['Winter pruning'])
        self.assertEqual(titles('?activity_type=not-a-uuid'), ['Morning watering', 'Winter pruning'])
