"""Sign-in for every page and for the bulk endpoint, and four fixes of 8 December 2026.

Without sign-in, the edit pages of assets and treatment materials, the report page and the two search lookups send the
browser to the sign-in page, and the bulk endpoint refuses the request. An invalid activity edit shows the form again,
an unknown report type gives a 404, a bulk item without a national ID gets a new animal, and the parcels page shows
each parcel with its own coordinates.
"""
import datetime
import json
import uuid

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase
from rest_framework.test import APIClient

from farm_activities.models import IrrigationOperation
from farm_management.management.commands.initial_setup import Command as InitialSetup
from farm_management.models import Farm, FarmAnimal, FarmParcel, Fertilizer

from .tests_validation import ApiTestCase, ref

PAGES = ['/farm-crops/{id}/', '/farm-animals/{id}/', '/agri-machines/{id}/', '/generic-assets/{id}/',
         '/fertilizers/{id}/', '/pesticides/{id}/', '/reports/livestock/', '/activities-autocomplete/?term=a',
         '/farm-animals/animal-group-autocomplete/?term=a', '/fertilizers/table/', '/pesticides/table/',
         '/fertilizers/autocomplete/?q=a', '/pesticides/autocomplete/?q=a']


def signed_in_client():
    """A web client with the sign-in cookie of a local user, as the GateKeeper sign-in leaves it."""
    User.objects.get_or_create(username='tester')
    client = Client()
    client.raise_request_exception = False  # a server error must show up as a 500, not an exception
    client.cookies[settings.JWT_COOKIE_NAME] = jwt.encode({'user_id': 'tester'}, settings.JWT_SIGNING_KEY,
                                                          algorithm=settings.JWT_ALG)
    return client


class SignInTestCase(TestCase):
    def setUp(self):
        self.fertiliser = Fertilizer.objects.create(name='Probe fertiliser', cost=1)

    def test_the_pages_send_a_visitor_to_the_sign_in_page(self):
        for page in PAGES:
            url = page.format(id=uuid.uuid4())
            for method in ('get', 'post'):
                response = getattr(Client(), method)(url)
                self.assertEqual(response.status_code, 302, (method, url))  # they answered without sign-in
                self.assertTrue(response['Location'].startswith('/login/'), (method, url, response['Location']))

    def test_a_visitor_cant_change_a_fertiliser(self):
        response = Client().post(f'/fertilizers/{self.fertiliser.id}/', {'name': 'Changed', 'cost': 2})
        self.assertEqual(response.status_code, 302)
        self.fertiliser.refresh_from_db()
        self.assertEqual(self.fertiliser.name, 'Probe fertiliser')

    def test_the_pages_still_open_when_signed_in(self):
        client = signed_in_client()
        self.assertEqual(client.get(f'/fertilizers/{self.fertiliser.id}/').status_code, 200)
        self.assertEqual(client.get('/reports/livestock/').status_code, 200)
        self.assertEqual(client.get('/activities-autocomplete/?term=a').status_code, 200)
        self.assertEqual(client.get('/farm-animals/animal-group-autocomplete/?term=a').status_code, 200)

    def test_an_unknown_report_type_gives_a_404(self):
        self.assertEqual(signed_in_client().get('/reports/no-such-report/').status_code, 404)  # it answered 500

    def test_the_bulk_endpoint_refuses_a_visitor(self):
        response = APIClient().post('/api/v1/bulk/animal-lactating-activities/?format=json', [], format='json')
        self.assertIn(response.status_code, (401, 403))  # it answered 201


class ActivityEditTestCase(TestCase):
    def test_an_invalid_edit_shows_the_form_again(self):
        InitialSetup().setup_initial_data()
        parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=Farm.objects.create(name='Farm'),
                                           parcel_type='arable')
        irrigation = IrrigationOperation.objects.create(
            title='Watering', start_datetime=datetime.datetime(2026, 5, 2, 10, tzinfo=datetime.timezone.utc),
            parcel=parcel, applied_amount=10, applied_amount_unit='mm')
        response = signed_in_client().post(f'/activities/{irrigation.id}/', {'title': ''})
        self.assertEqual(response.status_code, 200)  # it answered 500
        self.assertTrue(response.context['form'].errors)


class BulkAnimalTestCase(ApiTestCase):
    def item(self, **animal):
        return {'animal': {'species': 'cow', 'birthdate': '2022-03-01T00:00:00Z',
                           'hasAgriParcel': ref('Parcel', self.parcel.id), **animal}, 'activities': []}

    def post_bulk(self, items):
        return self.client.post('/api/v1/bulk/animal-lactating-activities/?format=json', items, format='json')

    def test_an_item_without_a_national_id_gets_a_new_animal(self):
        stored = FarmAnimal.objects.create(species='goat', parcel=self.parcel,
                                           birth_date=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc))
        response = self.post_bulk([self.item(), self.item(nationalID='')])
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(FarmAnimal.objects.count(), 3)  # the goat was used for both
        self.assertNotIn(str(stored.id), json.dumps(response.json()))

    def test_an_item_with_a_known_national_id_still_uses_that_animal(self):
        stored = FarmAnimal.objects.create(species='cow', parcel=self.parcel, national_id='BE-1',
                                           birth_date=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc))
        response = self.post_bulk([self.item(nationalID='BE-1')])
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(FarmAnimal.objects.count(), 1)
        self.assertIn(str(stored.id), json.dumps(response.json()))


class ParcelsPageTestCase(TestCase):
    def test_each_parcel_has_its_own_coordinates(self):
        farm = Farm.objects.create(name='Farm')
        for n, (lat, lon) in enumerate([('50.1', '4.1'), ('51.2', '5.2'), ('52.3', '6.3')]):
            FarmParcel.objects.create(identifier=f'Parcel {n}', farm=farm, parcel_type='arable', latitude=lat, longitude=lon)
        parcels = json.loads(signed_in_client().get('/farm-parcels/').context['farm_parcels'])
        self.assertEqual(len(parcels), 3)
        for parcel in parcels:
            stored = FarmParcel.objects.get(pk=parcel['pk'])
            self.assertEqual(parcel['coordinates'], f'{stored.latitude}, {stored.longitude}')
