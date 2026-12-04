from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from farm_management.models import Farm

FULL_FARM = {
    'name': 'Olive farm',
    'description': 'Olives and vines',
    'administrator': 'Maria Papadopoulou',
    'contactPerson': {'firstname': 'Maria', 'lastname': 'Papadopoulou'},
    'telephone': '+30 210 1234567',
    'vatID': 'EL123456789',
    'address': {
        'adminUnitL1': 'Greece', 'adminUnitL2': 'Thessaly', 'addressArea': 'District A',
        'municipality': 'Larissa', 'community': 'Community C', 'locatorName': 'Olive farm',
    },
}


class FarmDetailsApiTests(TestCase):
    """Only a farm's name is required; contact, VAT ID and address details are optional."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user(username='tester', password='x'))

    def _post(self, body):
        return self.client.post('/api/v1/Farm/?format=json', body, format='json')

    def test_a_farm_needs_only_a_name(self):
        response = self._post({'name': 'Small farm'})
        self.assertEqual(response.status_code, 201, response.content)
        farm = response.json()
        self.assertEqual(farm['name'], 'Small farm')
        self.assertEqual(farm['contactPerson'], {})
        self.assertIsNone(farm['vatID'])
        self.assertIsNone(farm['address']['municipality'])

    def test_empty_details_are_accepted_as_sent_by_a_form(self):
        body = {
            'name': 'Small farm', 'description': '', 'administrator': '', 'telephone': '', 'vatID': '',
            'contactPerson': {'firstname': '', 'lastname': ''},
            'address': {key: '' for key in FULL_FARM['address']},
        }
        response = self._post(body)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['contactPerson'], {})

    def test_a_farm_still_needs_a_name(self):
        response = self._post({'description': 'No name'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('name', response.json())

    def test_full_details_are_still_saved(self):
        response = self._post(FULL_FARM)
        self.assertEqual(response.status_code, 201, response.content)
        farm = response.json()
        self.assertEqual((farm['contactPerson']['firstname'], farm['contactPerson']['lastname']), ('Maria', 'Papadopoulou'))
        self.assertEqual((farm['vatID'], farm['telephone']), ('EL123456789', '+30 210 1234567'))
        self.assertEqual(farm['address']['adminUnitL1'], 'Greece')
        self.assertEqual(Farm.objects.get(name='Olive farm').locator_name, 'Olive farm')

    def test_a_contact_person_with_only_a_first_name_is_shown(self):
        response = self._post({'name': 'Small farm', 'contactPerson': {'firstname': 'Nikos'}})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['contactPerson']['firstname'], 'Nikos')

    def test_too_long_details_are_refused_without_a_server_error(self):
        response = self._post({'name': 'Small farm', 'telephone': '1' * 21})
        self.assertEqual(response.status_code, 400)
        self.assertIn('telephone', response.json())

    def test_changing_one_detail_keeps_the_others(self):
        farm_id = self._post(FULL_FARM).json()['@id'].split(':')[-1]
        response = self.client.patch(f'/api/v1/Farm/{farm_id}/?format=json', {'vatID': ''}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        farm = response.json()
        self.assertEqual(farm['vatID'], '')
        self.assertEqual(farm['address']['municipality'], 'Larissa')
