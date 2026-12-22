"""Tests of the fixes of 8 December 2026.

A compost addition keeps its materials when an update leaves them out, the activity form page redirects for a type
without a form instead of failing, and failures that were swallowed are logged. Calls to GateKeeper and the AgStack
asset registry have a time limit; nothing leaves the test.
"""
from unittest.mock import MagicMock, patch

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError
from django.db.models import QuerySet
from django.test import Client, TestCase, override_settings
from shapely.geometry import Point

from apis.filters import is_point_in_geometry
from farm_activities.models import AddRawMaterialOperation, FarmCalendarActivityType
from farm_calendar.utils.auth_backends import CustomJWTAuthenticationBackend
from farm_management.asset_registry import agstack
from farm_management.management.commands import service_registration
from farm_management.management.commands.initial_setup import Command as InitialSetup
from farm_management.models import FarmParcel

from .tests_validation import ApiTestCase, ref


def _built_in_type(key):
    definition = {k: v for k, v in settings.DEFAULT_CALENDAR_ACTIVITY_TYPES[key].items() if k != 'built_in_class'}
    return FarmCalendarActivityType.objects.create(**definition)


def _material(name, amount, unit='kg'):
    return {'typeName': name, 'quantityValue': {'unit': unit, 'numericValue': amount}}


class RawMaterialUpdateTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.raw_type = _built_in_type('add_raw_material_operation')
        body = self.activity(activityType=ref('FarmCalendarActivityType', self.raw_type.id),
                             operatedOn=ref('Parcel', self.parcel.id),
                             hasCompostMaterial=[_material('Olive pomace', 10, 't'), _material('Sheep manure', 3, 't')])
        response = self.post('AddRawMaterialOperations', body)
        self.assertEqual(response.status_code, 201, response.content)
        self.operation = AddRawMaterialOperation.objects.get()

    def materials(self):
        return sorted((q.material.name, float(q.applied_amount))
                      for q in self.operation.addrawmaterialcompostquantity_set.all())

    def update(self, method, body):
        return getattr(self.client, method)(f'/api/v1/AddRawMaterialOperations/{self.operation.id}/?format=json',
                                            body, format='json')

    def test_a_patch_of_other_fields_keeps_the_materials(self):
        response = self.update('patch', {'title': 'Renamed'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.materials(), [('Olive pomace', 10.0), ('Sheep manure', 3.0)])  # they were deleted

    def test_a_patch_with_materials_replaces_them_and_an_empty_list_clears_them(self):
        self.update('patch', {'hasCompostMaterial': [_material('Straw', 40)]})
        self.assertEqual(self.materials(), [('Straw', 40.0)])
        self.update('patch', {'hasCompostMaterial': []})
        self.assertEqual(self.materials(), [])

    def test_a_put_replaces_the_materials(self):
        body = self.update('patch', {}).json()
        body = {k: v for k, v in body.items() if k not in ('@id', '@type')}
        body['hasCompostMaterial'] = [_material('Wood chips', 120)]
        response = self.update('put', body)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.materials(), [('Wood chips', 120.0)])


class ActivityFormPageTestCase(TestCase):
    def test_a_type_without_a_form_redirects_to_the_type_choice(self):
        User.objects.create_user(username='tester', password='x')
        client = Client()
        client.cookies[settings.JWT_COOKIE_NAME] = jwt.encode({'user_id': 'tester'}, settings.JWT_SIGNING_KEY,
                                                              algorithm=settings.JWT_ALG)
        response = client.get('/register-activity/No such type')
        self.assertEqual(response.status_code, 302)  # it answered 500
        self.assertEqual(response['Location'], '/register-activity/select-type')


class SwallowedErrorsTestCase(TestCase):
    def test_a_boundary_that_cant_be_read_is_logged_and_contains_nothing(self):
        with self.assertLogs('apis.filters', level='WARNING') as logs:
            self.assertFalse(is_point_in_geometry('POLYGON ((nonsense', Point(1, 2)))
        self.assertIn("can't be read", logs.output[0])

    def test_a_new_local_user_that_cant_be_saved_is_logged(self):
        token = jwt.encode({'user_id': 'newcomer'}, settings.JWT_SIGNING_KEY, algorithm=settings.JWT_ALG)
        with patch.object(User, 'save', side_effect=DatabaseError('database went away')), \
                self.assertLogs('farm_calendar.utils.auth_backends', level='ERROR') as logs:
            self.assertIsNone(CustomJWTAuthenticationBackend().authenticate(None, token))
        self.assertIn("Couldn't save the new local user newcomer", logs.output[0])

    def test_a_user_created_by_a_parallel_first_request_is_found_not_duplicated(self):
        # Two of a new user's first requests both find no user; the second's create then hits the unique
        # username, and it must come back with the user the first request made (it used to be a 500).
        token = jwt.encode({'user_id': 'twin'}, settings.JWT_SIGNING_KEY, algorithm=settings.JWT_ALG)
        User.objects.create_user(username='twin', email='twin@farm.calendar')  # the first request's work
        original_get, looked_up = QuerySet.get, []

        def not_there_the_first_time(queryset, *args, **kwargs):
            looked_up.append(kwargs)
            if len(looked_up) == 1:
                raise User.DoesNotExist
            return original_get(queryset, *args, **kwargs)

        with patch.object(QuerySet, 'get', not_there_the_first_time), \
                patch.object(QuerySet, 'create', side_effect=IntegrityError('duplicate key value violates unique constraint')):
            user = CustomJWTAuthenticationBackend().authenticate(None, token)
        self.assertEqual(user.username, 'twin')
        self.assertEqual(User.objects.filter(username='twin').count(), 1)

    @override_settings(AGSTACK_ASSET_REGISTY_API_URL='http://agstack.example/', AGSTACK_AUTO_FALLBACK=True)
    def test_an_asset_registry_failure_is_logged_and_a_local_geo_id_used(self):
        failing = MagicMock()
        failing.return_value.register_field_boundary.side_effect = ConnectionError('registry down')
        with patch('farm_management.models.base.AgstackClient', failing), \
                self.assertLogs('farm_management.models.base', level='WARNING') as logs:
            from farm_management.models import Farm
            parcel = FarmParcel.objects.create(identifier='P', farm=Farm.objects.create(name='F'), parcel_type='arable',
                                               geometry='POLYGON ((0 0, 1 0, 1 1, 0 0))')
        self.assertTrue(parcel.geo_id)
        self.assertIn('local geo ID', logs.output[0])


class TimeLimitsTestCase(TestCase):
    @override_settings(AGSTACK_ASSET_REGISTY_API_URL='http://agstack.example/', AGSTACK_USER='u', AGSTACK_PASS='p',
                       AGSTACK_ENDPOINTS={'login': 'login/', 'register_field_boundary': 'register-field-boundary/'})
    def test_the_asset_registry_calls_have_a_time_limit_and_keep_the_cause(self):
        login = MagicMock(json=MagicMock(return_value={'access_token': 't'}))
        unreadable = MagicMock(status_code=200, json=MagicMock(side_effect=[{}, ValueError('not JSON')]))
        with patch.object(agstack.requests, 'post', side_effect=[login, unreadable]) as post:
            with self.assertRaises(ValueError) as error:
                agstack.AgstackClient().register_field_boundary('POLYGON ((0 0, 1 0, 1 1, 0 0))')
        self.assertTrue(all(c.kwargs['timeout'] == agstack.AGSTACK_TIMEOUT_SECONDS for c in post.call_args_list))
        self.assertIsInstance(error.exception.__cause__, ValueError)

    @override_settings(GATEKEEPER_API_LOGIN_URL='http://gatekeeper/api/login/', FARMCALENDAR_GATEKEEPER_USER='u',
                       FARMCALENDAR_GATEKEEPER_PASSWORD='p')
    def test_a_refused_gatekeeper_sign_in_stops_the_registration_with_a_command_error(self):
        with patch.object(service_registration.requests, 'post', return_value=MagicMock(status_code=401)) as post:
            with self.assertRaises(CommandError):
                service_registration.Command().login_to_gatekeeper()
        self.assertEqual(post.call_args.kwargs['timeout'], service_registration.GATEKEEPER_TIMEOUT_SECONDS)


class InitialSetupTestCase(TestCase):
    def test_saving_the_built_in_types_leaves_the_settings_whole(self):
        InitialSetup().setup_initial_data()
        built_in = [t for t in settings.DEFAULT_CALENDAR_ACTIVITY_TYPES.values() if 'built_in_class' in t]
        self.assertGreater(len(built_in), 5)  # they were taken out of the settings while saving
        self.assertEqual(FarmCalendarActivityType.objects.count(), len(settings.DEFAULT_CALENDAR_ACTIVITY_TYPES))

    def test_the_check_for_missing_default_types_takes_one_query(self):
        command = InitialSetup()
        self.assertTrue(command.check_for_initial_data())  # empty table
        command.setup_initial_data()
        with self.assertNumQueries(2):  # is there any type, and which of the defaults are there
            self.assertIsNone(command.check_for_initial_data())
        FarmCalendarActivityType.objects.filter(id=settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['irrigation']['id']).delete()
        self.assertTrue(command.check_for_initial_data())
