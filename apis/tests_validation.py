import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from farm_activities.models import CompostOperation, FarmCalendarActivityType
from farm_management.models import FarmAnimal, Farm, FarmCrop, FarmParcel

SQUARE = 'POLYGON ((23.70 37.90, 23.71 37.90, 23.71 37.91, 23.70 37.91, 23.70 37.90))'


def ref(kind, obj_id):
    return {'@type': kind, '@id': f'urn:farmcalendar:{kind}:{obj_id}'}


class ApiTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.raise_request_exception = False  # a server error must show up as a 500, not an exception
        self.client.force_authenticate(User.objects.create_user(username='tester', password='x'))
        self.farm = Farm.objects.create(name='Test farm')
        self.parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=self.farm, parcel_type='arable')
        self.activity_type = FarmCalendarActivityType.objects.create(name='Test type')

    def post(self, endpoint, body):
        return self.client.post(f'/api/v1/{endpoint}/?format=json', body, format='json')

    def assertRefused(self, response, field):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn(field, response.json())

    def activity(self, **fields):
        return {
            'activityType': ref('FarmCalendarActivityType', self.activity_type.id),
            'title': 'Test', 'details': '',
            'hasStartDatetime': '2026-05-02T10:00:00Z', 'hasEndDatetime': '2026-05-02T11:00:00Z',
            'responsibleAgent': 'Tester', 'usesAgriculturalMachinery': [], 'isPartOfActivity': None,
            **fields,
        }


class ActivityValidationTests(ApiTestCase):
    """Numbers and text are checked before they reach the database, so bad input gets a 400, never a 500."""

    def setUp(self):
        super().setUp()
        self.crop = FarmCrop.objects.create(name='Wheat', species='wheat', parcel=self.parcel)
        self.animal = FarmAnimal.objects.create(
            species='cow', birth_date=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc), parcel=self.parcel)

    def fertilisation(self, amount='10', **fields):
        body = {'operatedOn': ref('Parcel', self.parcel.id), 'usesFertilizer': None,
                'hasAppliedAmount': {'unit': 'kg', 'numericValue': amount}, 'hasApplicationMethod': 'spread'}
        body.update(fields)
        return self.activity(**body)

    def harvest(self, amount):
        return self.activity(hasAgriParcel=ref('Parcel', self.parcel.id), hasAgriCrop=ref('FarmCrop', self.crop.id),
                             productionAmount=amount)

    def lactation(self, **fields):
        measure = {'unit': 'kg', 'hasValue': '1'}
        body = self.activity(
            hasAgriParcel=ref('Parcel', self.parcel.id), hasAnimal=ref('Animal', self.animal.id),
            hasDaysInMilk='10', hasLactationNumber='2', hasControl='Morning',
            hasTotalMilkYield=measure, hasMilkYield=measure, hasRCS=measure, hasUrea=measure,
            hasFat=measure, hasProtein=measure, hasDryMatter=measure)
        body.update(fields)
        return body

    def test_a_normal_fertilisation_is_saved(self):
        self.assertEqual(self.post('FertilizationOperations', self.fertilisation()).status_code, 201)

    def test_an_amount_too_large_for_the_database_is_refused(self):
        self.assertRefused(self.post('FertilizationOperations', self.fertilisation('100000000')), 'hasAppliedAmount')

    def test_a_negative_amount_is_refused(self):
        self.assertRefused(self.post('FertilizationOperations', self.fertilisation('-5')), 'hasAppliedAmount')

    def test_overlong_text_is_refused(self):
        self.assertRefused(self.post('FertilizationOperations', self.fertilisation(hasApplicationMethod='x' * 256)),
                           'hasApplicationMethod')

    def test_a_harvest_amount_must_be_a_number(self):
        self.assertRefused(self.post('CropHarvestActivities', self.harvest({'unit': 'kg', 'hasValue': 'lots'})),
                           'productionAmount')
        self.assertRefused(self.post('CropHarvestActivities', self.harvest({'unit': 'kg', 'hasValue': '1e9'})),
                           'productionAmount')

    def test_a_harvest_amount_needs_a_unit(self):
        self.assertRefused(self.post('CropHarvestActivities', self.harvest({'unit': None, 'hasValue': '5'})),
                           'productionAmount')

    def test_a_normal_harvest_is_saved(self):
        response = self.post('CropHarvestActivities', self.harvest({'unit': 'kg', 'hasValue': '1250.5'}))
        self.assertEqual(response.status_code, 201, response.content)

    def test_milk_records_must_be_numbers(self):
        self.assertRefused(self.post('AnimalLactatingActivities', self.lactation(hasDaysInMilk='abc')), 'hasDaysInMilk')
        self.assertRefused(self.post('AnimalLactatingActivities', self.lactation(hasFat={'unit': 'kg', 'hasValue': '1,5'})),
                           'hasFat')

    def test_days_in_milk_and_lactation_number_are_whole_numbers(self):
        self.assertRefused(self.post('AnimalLactatingActivities', self.lactation(hasDaysInMilk='3.5')), 'hasDaysInMilk')
        self.assertRefused(self.post('AnimalLactatingActivities', self.lactation(hasLactationNumber='0')), 'hasLactationNumber')

    def test_milk_measurements_need_a_unit(self):
        self.assertRefused(self.post('AnimalLactatingActivities', self.lactation(hasFat={'unit': None, 'hasValue': '3'})),
                           'hasFat')

    def test_a_normal_milk_record_is_saved(self):
        response = self.post('AnimalLactatingActivities', self.lactation())
        self.assertEqual(response.status_code, 201, response.content)

    def test_an_observation_without_a_unit_is_still_accepted(self):
        body = {
            'activityType': ref('FarmCalendarActivityType', self.activity_type.id), 'title': 'Stage', 'details': '',
            'phenomenonTime': '2026-05-02T10:00:00Z', 'hasEndDatetime': None,
            'hasAgriParcel': ref('Parcel', self.parcel.id), 'isPartOfActivity': None,
            'hasResult': {'unit': None, 'hasValue': 'BBCH 65'}, 'observedProperty': 'Growth stage',
        }
        self.assertEqual(self.post('Observations', body).status_code, 201)

    def test_a_compost_pile_name_is_kept_whole(self):
        response = self.post('CompostOperations', self.activity(
            hasAgriParcel=ref('Parcel', self.parcel.id), isOperatedOn=ref('CompostPile', 'North pile 2')))
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(CompostOperation.objects.get().compost_pile_id, 'North pile 2')

    def test_a_compost_pile_name_with_a_colon_is_refused_not_cut(self):
        response = self.post('CompostOperations', self.activity(
            hasAgriParcel=ref('Parcel', self.parcel.id), isOperatedOn=ref('CompostPile', 'Pile:A')))
        self.assertRefused(response, 'isOperatedOn')
        self.assertFalse(CompostOperation.objects.exists())

    def test_an_id_that_is_not_text_is_refused(self):
        body = self.fertilisation(operatedOn={'@type': 'Parcel', '@id': 123})
        self.assertRefused(self.post('FertilizationOperations', body), 'operatedOn')


class ParcelBoundaryTests(ApiTestCase):
    """A parcel's boundary must be a valid polygon with longitude and latitude in range."""

    def parcel_body(self, wkt, **fields):
        body = {
            'identifier': 'P', 'category': 'arable', 'description': '',
            'validFrom': '2025-01-01T00:00:00Z', 'validTo': '2025-12-31T00:00:00Z',
            'area': '100', 'hasIrrigationFlow': None, 'inRegion': 'R', 'hasToponym': 'T',
            'isNitroArea': False, 'isNatura2000Area': False, 'isPdopgArea': False, 'isIrrigated': False,
            'isCultivatedInLevels': False, 'isGroundSlope': False, 'depiction': None,
            'hasGeometry': {'asWKT': wkt}, 'location': {'lat': '37.9', 'long': '23.7'},
            'farm': ref('Farm', self.farm.id),
        }
        body.update(fields)
        return body

    def assertBoundaryRefused(self, wkt):
        response = self.post('FarmParcels', self.parcel_body(wkt))
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('asWKT', response.json()['hasGeometry'])

    def test_a_valid_boundary_is_saved(self):
        self.assertEqual(self.post('FarmParcels', self.parcel_body(SQUARE)).status_code, 201)

    def test_text_that_is_not_wkt_is_refused(self):
        self.assertBoundaryRefused('not a polygon')

    def test_an_unclosed_ring_is_refused(self):
        self.assertBoundaryRefused('POLYGON ((23.70 37.90, 23.71 37.90, 23.71 37.91))')

    def test_a_point_is_not_a_boundary(self):
        self.assertBoundaryRefused('POINT (23.7 37.9)')

    def test_coordinates_out_of_range_are_refused(self):
        self.assertBoundaryRefused('POLYGON ((500 37.90, 501 37.90, 501 37.91, 500 37.91, 500 37.90))')

    def test_a_boundary_that_crosses_itself_is_refused(self):
        self.assertBoundaryRefused('POLYGON ((23.70 37.90, 23.71 37.91, 23.71 37.90, 23.70 37.91, 23.70 37.90))')

    def test_a_boundary_saved_earlier_can_be_kept_when_editing(self):
        crossed = 'POLYGON ((23.70 37.90, 23.71 37.91, 23.71 37.90, 23.70 37.91, 23.70 37.90))'
        parcel = FarmParcel.objects.create(identifier='Old', farm=self.farm, parcel_type='arable', geometry=crossed)
        response = self.client.patch(f'/api/v1/FarmParcels/{parcel.id}/?format=json',
                                     {'identifier': 'Old, renamed', 'hasGeometry': {'asWKT': crossed}}, format='json')
        self.assertEqual(response.status_code, 200, response.content)

    def test_overlong_category_is_refused(self):
        self.assertRefused(self.post('FarmParcels', self.parcel_body(SQUARE, category='x' * 51)), 'category')


class CatalogueValidationTests(ApiTestCase):
    base = {'hasCommercialName': 'Product', 'hasCost': '1', 'isPricePer': 'kg', 'hasActiveSubstance': 'A',
            'isTargetedTowards': 'Weeds'}

    def test_a_negative_preharvest_interval_is_refused(self):
        self.assertRefused(self.post('Pesticides', {**self.base, 'hasPreharvestInterval': -7}), 'hasPreharvestInterval')

    def test_a_preharvest_interval_too_large_for_the_database_is_refused(self):
        self.assertRefused(self.post('Pesticides', {**self.base, 'hasPreharvestInterval': 2147483648}),
                           'hasPreharvestInterval')

    def test_an_overlong_commercial_name_is_refused(self):
        self.assertRefused(self.post('Pesticides', {**self.base, 'hasCommercialName': 'x' * 101,
                                                    'hasPreharvestInterval': 7}), 'hasCommercialName')

    def test_a_normal_pesticide_is_saved(self):
        self.assertEqual(self.post('Pesticides', {**self.base, 'hasPreharvestInterval': 14}).status_code, 201)
