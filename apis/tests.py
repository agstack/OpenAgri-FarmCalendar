import uuid

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from farm_activities.models import FarmCalendarActivityType
from farm_management.models import Farm, FarmCrop, FarmParcel


class CropActivityApiTests(TestCase):
    """The four crop activities (planting, harvest, start and end of cultivation) through the API."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(User.objects.create_user(username='tester', password='x'))
        farm = Farm.objects.create(name='Test farm')
        self.parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=farm, parcel_type='arable')
        self.crop = FarmCrop.objects.create(name='Wheat', species='Triticum aestivum', parcel=self.parcel)

    def _post_and_read_back(self, endpoint, extra):
        activity_type = FarmCalendarActivityType.objects.create(name=f'Type {uuid.uuid4()}')
        body = {
            'activityType': {'@type': 'FarmCalendarActivityType', '@id': f'urn:farmcalendar:FarmCalendarActivityType:{activity_type.id}'},
            'title': 'Test record',
            'hasStartDatetime': '2026-03-01T08:00:00Z',
            'hasAgriParcel': {'@type': 'Parcel', '@id': f'urn:farmcalendar:Parcel:{self.parcel.id}'},
            'hasAgriCrop': {'@type': 'FarmCrop', '@id': f'urn:farmcalendar:FarmCrop:{self.crop.id}'},
            'usesAgriculturalMachinery': [],
            **extra,
        }
        created = self.client.post(f'/api/v1/{endpoint}/?format=json', body, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        record = created.json()
        self.assertEqual(record['hasAgriParcel']['@id'], f'urn:farmcalendar:Parcel:{self.parcel.id}')
        self.assertEqual(record['hasAgriCrop']['@id'], f'urn:farmcalendar:FarmCrop:{self.crop.id}')

        record_id = record['@id'].split(':')[-1]
        self.assertEqual(self.client.get(f'/api/v1/{endpoint}/{record_id}/?format=json').status_code, 200)
        listed = self.client.get(f'/api/v1/{endpoint}/', {'parcel': str(self.parcel.id), 'format': 'json'})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([r['@id'] for r in listed.json()], [record['@id']])
        return record

    def test_crop_planting(self):
        record = self._post_and_read_back('CropPlantingActivities', {
            'plantingFrom': 'seed',
            'hasAppliedAmount': {'unit': 'kg', 'numericValue': '120.00'},
            'hasArea': '2.50',
        })
        self.assertEqual(record['plantingFrom'], 'seed')

    def test_crop_harvest(self):
        record = self._post_and_read_back('CropHarvestActivities', {
            'productionAmount': {'unit': 't', 'hasValue': '6.40'},
            'hasArea': '2.50',
        })
        self.assertEqual(record['productionAmount']['unit'], 't')

    def test_start_of_cultivation(self):
        record = self._post_and_read_back('StartCultivationActivities', {'cultivationSeason': '2026/2027'})
        self.assertEqual(record['cultivationSeason'], '2026/2027')

    def test_end_of_cultivation(self):
        record = self._post_and_read_back('EndCultivationActivities', {'cultivationSeason': '2026/2027'})
        self.assertEqual(record['cultivationSeason'], '2026/2027')
