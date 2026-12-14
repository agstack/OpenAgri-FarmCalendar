"""Animals' entry and leaving dates and previous owner, fields that may be left out (a fertiliser's nutrient
concentration, an activity's machinery), and the Web UI's sign-in cookie ending with its token.

The animal fields were stored but not in the API (issue #66 at agstack/OpenAgri-FarmCalendar); the concentration was
required although not every label gives one (#80); the machinery field had to be sent even when empty (#129); the
sign-in cookie lasted for the browser session instead of the token's lifetime (#55).
"""
import datetime

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase

from farm_management.models import FarmAnimal, Fertilizer

from .tests_asset_rules import ApiTestCase as AssetApiTestCase
from .tests_asset_rules import ref
from .tests_validation import ApiTestCase as ActivityApiTestCase


class AnimalDatesTests(AssetApiTestCase):
    def animal(self, **fields):
        return {'name': 'Bella', 'species': 'cattle', 'birthdate': '2022-07-28T00:00:00Z', 'sex': 1,
                'hasAgriParcel': ref('Parcel', self.parcel.id), **fields}

    def test_entry_and_leaving_dates_and_previous_owner_are_saved_and_shown(self):
        response = self.post('FarmAnimals', self.animal(entryDate='2022-07-28', leavingDate='2024-06-15',
                                                        previousOwner='FR 56 127 755'))
        self.assertSaved(response)
        body = response.json()
        self.assertEqual((body['entryDate'], body['leavingDate'], body['previousOwner']),
                         ('2022-07-28', '2024-06-15', 'FR 56 127 755'))
        animal = FarmAnimal.objects.get(name='Bella')
        self.assertEqual((animal.entry_date, animal.leaving_date, animal.previous_owner),
                         (datetime.date(2022, 7, 28), datetime.date(2024, 6, 15), 'FR 56 127 755'))

    def test_they_may_be_left_out_as_before(self):
        response = self.post('FarmAnimals', self.animal())
        self.assertSaved(response)
        self.assertEqual((response.json()['entryDate'], response.json()['leavingDate'],
                          response.json()['previousOwner']), (None, None, None))

    def test_a_leaving_date_before_the_entry_date_is_refused(self):
        self.assertRefused(self.post('FarmAnimals', self.animal(entryDate='2024-04-22', leavingDate='2024-04-21')),
                           'leavingDate')

    def test_a_change_is_checked_against_the_stored_dates(self):
        animal_id = self.post('FarmAnimals', self.animal(entryDate='2024-04-22')).json()['@id'].split(':')[-1]
        self.assertRefused(self.patch('FarmAnimals', animal_id, {'leavingDate': '2024-01-01'}), 'leavingDate')
        self.assertSaved(self.patch('FarmAnimals', animal_id, {'leavingDate': '2024-06-15'}), 200)

    def test_null_or_empty_clears_them(self):
        animal_id = self.post('FarmAnimals', self.animal(entryDate='2024-04-22', previousOwner='Farm X')
                              ).json()['@id'].split(':')[-1]
        self.assertSaved(self.patch('FarmAnimals', animal_id, {'entryDate': None, 'previousOwner': ''}), 200)
        animal = FarmAnimal.objects.get(name='Bella')
        self.assertEqual((animal.entry_date, animal.previous_owner), (None, None))


class FertiliserConcentrationTests(AssetApiTestCase):
    base = {'hasCommercialName': 'Product', 'hasCost': '1', 'isPricePer': 'kg', 'hasActiveSubstance': 'A',
            'isTargetedTowards': 'Weeds'}

    def test_the_concentration_may_be_left_out_or_empty(self):
        self.assertSaved(self.post('Fertilizers', self.base))
        self.assertSaved(self.post('Fertilizers', {**self.base, 'hasCommercialName': 'Other',
                                                   'hasNutrientConcentration': ''}))
        self.assertEqual(Fertilizer.objects.get(name='Product').nutrient_concentration, '')

    def test_a_given_concentration_is_still_checked(self):
        self.assertRefused(self.post('Fertilizers', {**self.base, 'hasNutrientConcentration': 'banana'}),
                           'hasNutrientConcentration')
        self.assertSaved(self.post('Fertilizers', {**self.base, 'hasNutrientConcentration': '15-2-15'}))

    def test_a_concentration_can_be_removed(self):
        fertiliser = Fertilizer.objects.create(name='Old', cost=1, price_unit='kg', active_substance='A',
                                               targeted_towards='Weeds', nutrient_concentration='15-2-15')
        self.assertSaved(self.patch('Fertilizers', fertiliser.id, {'hasNutrientConcentration': ''}), 200)
        fertiliser.refresh_from_db()
        self.assertEqual(fertiliser.nutrient_concentration, '')
        self.assertEqual(str(fertiliser), 'Old - A')


class ActivityWithoutMachineryTests(ActivityApiTestCase):
    def test_the_machinery_field_may_be_left_out(self):
        body = self.activity()
        del body['usesAgriculturalMachinery']
        response = self.post('FarmCalendarActivities', body)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['usesAgriculturalMachinery'], [])


class SignInCookieTests(TestCase):
    def sign_in(self, **claims):
        User.objects.get_or_create(username='tester')
        token = jwt.encode({'user_id': 'tester', **claims}, settings.JWT_SIGNING_KEY, algorithm=settings.JWT_ALG)
        return Client().get(f'/post_auth/?{settings.POST_AUTH_TOKEN_ATTRIBUTE}={token}')

    def test_the_cookie_ends_with_the_token_and_scripts_cant_read_it(self):
        expires = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0) + datetime.timedelta(hours=1)
        response = self.sign_in(exp=int(expires.timestamp()))
        self.assertEqual(response.status_code, 302)
        cookie = response.cookies[settings.JWT_COOKIE_NAME]
        self.assertEqual(cookie['expires'], expires.strftime('%a, %d %b %Y %H:%M:%S GMT'))
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')

    def test_a_token_without_an_expiry_still_signs_in(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.cookies[settings.JWT_COOKIE_NAME]['expires'], '')
