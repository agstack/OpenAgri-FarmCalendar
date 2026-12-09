from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from farm_management.models import Farm, FarmParcel


class MachineDetailsApiTests(TestCase):
    """Manufacturer, model, serial number and purchase date are optional for a machine."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user(username='tester', password='x'))
        farm = Farm.objects.create(name='Test farm')
        self.parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=farm, parcel_type='arable')

    def _post(self, extra):
        body = {
            'name': 'Old trailer',
            'machine_type': 'trailer_transport',
            'hasAgriParcel': {'@type': 'Parcel', '@id': f'urn:farmcalendar:Parcel:{self.parcel.id}'},
            **extra,
        }
        return self.client.post('/api/v1/AgriculturalMachines/?format=json', body, format='json')

    def test_a_machine_needs_no_manufacturer_model_serial_number_or_purchase_date(self):
        response = self._post({})
        self.assertEqual(response.status_code, 201, response.content)
        machine = response.json()
        self.assertEqual((machine['manufacturer'], machine['model'], machine['seria_number']), ('', '', ''))
        self.assertIsNone(machine['purchase_date'])

    def test_empty_details_are_accepted_as_sent_by_a_form(self):
        response = self._post({'manufacturer': '', 'model': '', 'seria_number': '', 'purchase_date': None})
        self.assertEqual(response.status_code, 201, response.content)

    def test_full_details_are_still_saved(self):
        response = self._post({'manufacturer': 'Kuhn', 'model': 'Axis 40.2', 'seria_number': 'SN-123',
                               'purchase_date': '2024-03-01', 'machine_type': 'fertiliser_spreader'})
        self.assertEqual(response.status_code, 201, response.content)
        machine = response.json()
        self.assertEqual((machine['manufacturer'], machine['model'], machine['seria_number'], machine['purchase_date']),
                         ('Kuhn', 'Axis 40.2', 'SN-123', '2024-03-01'))
