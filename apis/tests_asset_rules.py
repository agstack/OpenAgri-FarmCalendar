import datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from farm_management.models import (
    AgriculturalMachine, Farm, FarmAnimal, FarmCrop, FarmParcel, Fertilizer,
)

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

    def post(self, endpoint, body):
        return self.client.post(f'/api/v1/{endpoint}/?format=json', body, format='json')

    def patch(self, endpoint, obj_id, body):
        return self.client.patch(f'/api/v1/{endpoint}/{obj_id}/?format=json', body, format='json')

    def assertSaved(self, response, status=201):
        self.assertEqual(response.status_code, status, response.content)

    def assertRefused(self, response, field, message=None):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn(field, response.json())
        if message:
            self.assertIn(message, str(response.json()[field]))


class FarmFormatTests(ApiTestCase):
    """The phone and VAT ID formats of the dashboard's farm form, for new or changed values."""

    def farm_body(self, **fields):
        body = {
            'name': 'Olive farm', 'description': 'Olives', 'administrator': 'Maria',
            'contactPerson': {'firstname': 'Maria', 'lastname': 'P'},
            'telephone': '+30 (210) 123-4567', 'vatID': 'EL 123.456-789',
            'address': {'adminUnitL1': 'GR', 'adminUnitL2': 'Attica', 'addressArea': 'A', 'municipality': 'M',
                        'community': 'C', 'locatorName': 'L'},
        }
        body.update(fields)
        return body

    def test_a_usual_phone_number_and_vat_id_are_saved(self):
        self.assertSaved(self.post('Farm', self.farm_body()))

    def test_a_phone_number_with_letters_is_refused(self):
        self.assertRefused(self.post('Farm', self.farm_body(telephone='call 2101234567')), 'telephone',
                           'Use only digits, spaces, brackets, dashes or dots')

    def test_a_phone_number_needs_6_to_15_digits(self):
        self.assertRefused(self.post('Farm', self.farm_body(telephone='12345')), 'telephone', '6 to 15 digits')
        self.assertRefused(self.post('Farm', self.farm_body(telephone='+1234567890123456')), 'telephone', '6 to 15 digits')

    def test_a_plus_only_at_the_start(self):
        self.assertRefused(self.post('Farm', self.farm_body(telephone='210+1234567')), 'telephone')

    def test_a_vat_id_with_other_signs_is_refused(self):
        self.assertRefused(self.post('Farm', self.farm_body(vatID='EL#123456')), 'vatID',
                           'Use only letters, digits, spaces, dots and dashes.')

    def test_a_farm_saved_earlier_with_other_formats_can_still_be_edited(self):
        farm = Farm.objects.create(name='Old', telephone='ext. 12', vat_id='EL/123')
        body = self.farm_body(name='Old, renamed', telephone='ext. 12', vatID='EL/123')
        self.assertSaved(self.patch('Farm', farm.id, body), 200)
        self.assertRefused(self.patch('Farm', farm.id, {'telephone': 'ext. 13'}), 'telephone')
        self.assertRefused(self.patch('Farm', farm.id, {'vatID': 'EL/124'}), 'vatID')


class ParcelRuleTests(ApiTestCase):
    def parcel_body(self, **fields):
        body = {
            'identifier': 'P', 'category': 'arable', 'description': '', 'area': '100', 'hasIrrigationFlow': None,
            'isNitroArea': False, 'isNatura2000Area': False, 'isPdopgArea': False, 'isIrrigated': False,
            'isCultivatedInLevels': False, 'isGroundSlope': False, 'depiction': None,
            'hasGeometry': {'asWKT': SQUARE}, 'location': {'lat': '37.9', 'long': '23.7'},
            'farm': ref('Farm', self.farm.id),
        }
        body.update(fields)
        return body

    def test_validity_period_region_and_toponym_are_optional(self):
        response = self.post('FarmParcels', self.parcel_body())
        self.assertSaved(response)
        self.assertIsNone(response.json()['validTo'])
        self.assertSaved(self.post('FarmParcels', self.parcel_body(validFrom=None, validTo=None, inRegion='', hasToponym='')))
        self.assertSaved(self.post('FarmParcels', self.parcel_body(validFrom='2025-01-01T00:00:00Z', inRegion=None)))

    def test_a_new_parcel_is_active(self):
        response = self.post('FarmParcels', self.parcel_body())
        self.assertSaved(response)
        self.assertEqual(response.json()['status'], 1)

    def test_valid_to_before_valid_from_is_refused(self):
        body = self.parcel_body(validFrom='2025-06-01T00:00:00Z', validTo='2025-05-31T00:00:00Z')
        self.assertRefused(self.post('FarmParcels', body), 'validTo', 'Valid to must be on or after valid from.')
        same_moment = self.parcel_body(validFrom='2025-06-01T00:00:00Z', validTo='2025-06-01T00:00:00Z')
        self.assertSaved(self.post('FarmParcels', same_moment))

    def test_a_changed_date_is_compared_with_the_stored_one(self):
        parcel = FarmParcel.objects.create(identifier='P2', farm=self.farm, parcel_type='arable',
                                           valid_from=datetime.datetime(2025, 6, 1, tzinfo=datetime.timezone.utc))
        self.assertRefused(self.patch('FarmParcels', parcel.id, {'validTo': '2025-01-01T00:00:00Z'}), 'validTo')
        self.assertSaved(self.patch('FarmParcels', parcel.id, {'validTo': '2025-12-31T00:00:00Z'}), 200)
        self.assertRefused(self.patch('FarmParcels', parcel.id, {'validFrom': '2026-01-01T00:00:00Z'}), 'validTo')

    def test_a_period_saved_earlier_is_kept_when_editing_something_else(self):
        parcel = FarmParcel.objects.create(identifier='Old', farm=self.farm, parcel_type='arable',
                                           valid_from=datetime.datetime(2025, 6, 1, tzinfo=datetime.timezone.utc),
                                           valid_to=datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc))
        body = {'identifier': 'Old, renamed', 'validFrom': '2025-06-01T00:00:00Z', 'validTo': '2025-01-01T00:00:00Z'}
        self.assertSaved(self.patch('FarmParcels', parcel.id, body), 200)

    def test_negative_area_and_irrigation_flow_are_refused(self):
        self.assertRefused(self.post('FarmParcels', self.parcel_body(area='-1')), 'area')
        self.assertRefused(self.post('FarmParcels', self.parcel_body(hasIrrigationFlow='-0.5')), 'hasIrrigationFlow')
        self.assertSaved(self.post('FarmParcels', self.parcel_body(area='0', hasIrrigationFlow='0')))

    def test_location_must_be_on_the_globe(self):
        self.assertRefused(self.post('FarmParcels', self.parcel_body(location={'lat': '999', 'long': '23.7'})), 'location')
        self.assertRefused(self.post('FarmParcels', self.parcel_body(location={'lat': '-90.5', 'long': '23.7'})), 'location')
        self.assertRefused(self.post('FarmParcels', self.parcel_body(location={'lat': '37.9', 'long': '180.01'})), 'location')
        self.assertSaved(self.post('FarmParcels', self.parcel_body(location={'lat': '90', 'long': '-180'})))


class CropCoefficientTests(ApiTestCase):
    def crop_body(self, **fields):
        body = {'name': 'Wheat', 'cropSpecies': {'name': 'wheat', 'variety': 'durum'},
                'hasAgriParcel': ref('Parcel', self.parcel.id)}
        body.update(fields)
        return body

    def test_coefficients_between_0_and_2_are_saved(self):
        self.assertSaved(self.post('FarmCrops', self.crop_body(kc_init='0.3', kc_mid='1.15', kc_end='0.25')))
        self.assertSaved(self.post('FarmCrops', self.crop_body(kc_init='0', kc_mid='2')))

    def test_coefficients_may_be_left_empty(self):
        self.assertSaved(self.post('FarmCrops', self.crop_body()))
        response = self.post('FarmCrops', self.crop_body(kc_init='', kc_mid=None, kc_end='0.4'))
        self.assertSaved(response)
        self.assertIsNone(response.json()['kc_init'])

    def test_coefficients_out_of_range_are_refused(self):
        self.assertRefused(self.post('FarmCrops', self.crop_body(kc_init='-1')), 'kc_init')
        self.assertRefused(self.post('FarmCrops', self.crop_body(kc_mid='99')), 'kc_mid')
        self.assertRefused(self.post('FarmCrops', self.crop_body(kc_end='2.01')), 'kc_end')


class AnimalRuleTests(ApiTestCase):
    def animal_body(self, **fields):
        body = {'species': 'cow', 'birthdate': '2022-03-01T00:00:00Z', 'hasAgriParcel': ref('Parcel', self.parcel.id)}
        body.update(fields)
        return body

    def make_animal(self, **fields):
        return FarmAnimal.objects.create(
            species='cow', parcel=self.parcel, national_id='GR123', animal_group='Herd A',
            birth_date=datetime.datetime(2022, 3, 1, tzinfo=datetime.timezone.utc), **fields)

    def test_a_birth_date_in_the_future_is_refused(self):
        tomorrow = (timezone.now() + datetime.timedelta(days=1)).isoformat()
        self.assertRefused(self.post('FarmAnimals', self.animal_body(birthdate=tomorrow)), 'birthdate',
                           "The birth date can't be in the future.")
        self.assertSaved(self.post('FarmAnimals', self.animal_body(birthdate=timezone.now().isoformat())))

    def test_a_future_birth_date_saved_earlier_can_be_kept_when_editing(self):
        future = timezone.now() + datetime.timedelta(days=30)
        animal = FarmAnimal.objects.create(species='cow', parcel=self.parcel, birth_date=future)
        self.assertSaved(self.patch('FarmAnimals', animal.id, {'name': 'Daisy', 'birthdate': future.isoformat()}), 200)

    def test_the_national_id_can_be_cleared(self):
        animal = self.make_animal()
        self.assertSaved(self.patch('FarmAnimals', animal.id, {'nationalID': ''}), 200)
        animal.refresh_from_db()
        self.assertIsNone(animal.national_id)
        animal.national_id = 'GR123'
        animal.save()
        self.assertSaved(self.patch('FarmAnimals', animal.id, {'nationalID': None}), 200)
        animal.refresh_from_db()
        self.assertIsNone(animal.national_id)

    def test_the_animal_group_can_be_cleared(self):
        animal = self.make_animal()
        response = self.patch('FarmAnimals', animal.id, {'isMemberOfAnimalGroup': {'hasName': ''}})
        self.assertSaved(response, 200)
        self.assertEqual(response.json()['isMemberOfAnimalGroup'], {})
        animal.refresh_from_db()
        self.assertIsNone(animal.animal_group)
        animal.animal_group = 'Herd A'
        animal.save()
        self.assertSaved(self.patch('FarmAnimals', animal.id, {'isMemberOfAnimalGroup': None}), 200)
        animal.refresh_from_db()
        self.assertIsNone(animal.animal_group)

    def test_leaving_out_the_national_id_and_group_keeps_them(self):
        animal = self.make_animal()
        self.assertSaved(self.patch('FarmAnimals', animal.id, {'name': 'Daisy'}), 200)
        animal.refresh_from_db()
        self.assertEqual((animal.national_id, animal.animal_group), ('GR123', 'Herd A'))

    def test_a_new_animal_without_national_id_or_group(self):
        response = self.post('FarmAnimals', self.animal_body(nationalID='', isMemberOfAnimalGroup={'hasName': ''}))
        self.assertSaved(response)
        animal = FarmAnimal.objects.get()
        self.assertEqual((animal.national_id, animal.animal_group), (None, None))


class MachinePurchaseDateTests(ApiTestCase):
    def machine_body(self, purchase_date, **fields):
        body = {'name': 'Tractor', 'hasAgriParcel': ref('Parcel', self.parcel.id), 'purchase_date': purchase_date,
                'manufacturer': 'Maker', 'model': 'M1', 'seria_number': 'S1'}
        body.update(fields)
        return body

    def test_a_purchase_date_in_the_future_is_refused(self):
        later = (timezone.now().date() + datetime.timedelta(days=3)).isoformat()
        self.assertRefused(self.post('AgriculturalMachines', self.machine_body(later)), 'purchase_date',
                           "The purchase date can't be in the future.")

    def test_today_is_accepted_in_every_time_zone(self):
        self.assertSaved(self.post('AgriculturalMachines', self.machine_body(timezone.now().date().isoformat())))
        tomorrow_utc = (timezone.now().date() + datetime.timedelta(days=1)).isoformat()
        self.assertSaved(self.post('AgriculturalMachines', self.machine_body(tomorrow_utc)))

    def test_a_future_purchase_date_saved_earlier_can_be_kept_when_editing(self):
        later = timezone.now().date() + datetime.timedelta(days=60)
        machine = AgriculturalMachine.objects.create(name='Old', parcel=self.parcel, purchase_date=later,
                                                     manufacturer='Maker', model='M1', seria_number='S1')
        self.assertSaved(self.patch('AgriculturalMachines', machine.id, {'name': 'Renamed', 'purchase_date': later.isoformat()}), 200)


class CatalogueRuleTests(ApiTestCase):
    base = {'hasCommercialName': 'Product', 'hasCost': '1', 'isPricePer': 'kg', 'hasActiveSubstance': 'A',
            'isTargetedTowards': 'Weeds'}

    def fertiliser(self, npk='15-2-15', **fields):
        return {**self.base, 'hasNutrientConcentration': npk, **fields}

    def test_a_negative_cost_is_refused(self):
        self.assertRefused(self.post('Fertilizers', self.fertiliser(hasCost='-1')), 'hasCost')
        self.assertRefused(self.post('Pesticides', {**self.base, 'hasCost': '-0.01', 'hasPreharvestInterval': 7}), 'hasCost')
        self.assertSaved(self.post('Pesticides', {**self.base, 'hasCost': '0', 'hasPreharvestInterval': 7}))

    def test_usual_nutrient_concentrations_are_saved(self):
        for npk in ['15-2-15', '0-0-60', '15.5-0-0 + 26.5 CaO', '5-5-5 + 10%', '15-15-15 + 10 SO3',
                    '12-12-17 + 2MgO + 0,5 B', '20 - 10 - 10']:
            with self.subTest(npk=npk):
                self.assertSaved(self.post('Fertilizers', self.fertiliser(npk)))

    def test_other_nutrient_concentrations_are_refused(self):
        for npk in ['banana', '15-2', '15-2-15-3', '20.00', '15-2-15 SO3', '15-2-15 + ', 'N15 P2 K15']:
            with self.subTest(npk=npk):
                self.assertRefused(self.post('Fertilizers', self.fertiliser(npk)), 'hasNutrientConcentration',
                                   'Use the N-P-K form, e.g. 15-2-15')

    def test_a_concentration_saved_earlier_can_be_kept_when_editing(self):
        fertiliser = Fertilizer.objects.create(name='Old', cost=Decimal('1'), price_unit='kg', active_substance='A',
                                               targeted_towards='Weeds', nutrient_concentration='20.00')
        self.assertSaved(self.patch('Fertilizers', fertiliser.id, self.fertiliser('20.00', hasCommercialName='Renamed')), 200)
        self.assertRefused(self.patch('Fertilizers', fertiliser.id, {'hasNutrientConcentration': 'banana'}),
                           'hasNutrientConcentration')
        self.assertSaved(self.patch('Fertilizers', fertiliser.id, {'hasNutrientConcentration': '20-0-0'}), 200)
