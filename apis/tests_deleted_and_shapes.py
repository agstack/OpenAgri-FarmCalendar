"""Three repairs of the 22 December audit: deleted farms and parcels are neither served nor accepted by the API,
a malformed Authorization header is not a server error, and the bulk endpoint refuses a body of the wrong shape."""
from django.test import TestCase
from rest_framework.test import APIClient

from farm_management.models import Farm, FarmParcel

from .tests_sign_in import signed_in_client
from .tests_validation import ApiTestCase, ref


class DeletedRecordsStayOutOfTheApiTests(ApiTestCase):
    def test_a_deleted_parcel_is_not_listed_served_or_accepted(self):
        gone = FarmParcel.objects.create(identifier='Gone', farm=self.farm, parcel_type='arable')
        gone.soft_delete()
        listed = self.client.get('/api/v1/FarmParcels/?format=json').json()
        self.assertEqual([p['identifier'] for p in listed], ['Parcel 1'])
        self.assertEqual(self.client.get(f'/api/v1/FarmParcels/{gone.id}/?format=json').status_code, 404)
        body = self.activity()
        body['hasAgriParcel'] = ref('FarmParcel', gone.id)
        self.assertEqual(self.post('FarmCalendarActivities', body).status_code, 400)

    def test_a_deleted_farm_is_not_listed_or_accepted_for_a_parcel(self):
        gone = Farm.objects.create(name='Gone farm')
        gone.soft_delete()
        listed = self.client.get('/api/v1/Farm/?format=json').json()
        self.assertEqual([f['name'] for f in listed], ['Test farm'])
        response = self.post('FarmParcels', {'identifier': 'New', 'parcel_type': 'arable', 'farm': ref('Farm', gone.id)})
        self.assertEqual(response.status_code, 400, response.content)


class MalformedAuthorizationHeaderTests(TestCase):
    def test_the_api_refuses_without_a_server_error(self):
        for header in ('Bearer', 'Bearer ', 'Token abc', 'Basic dXNlcjpwYXNz', ' '):
            client = APIClient()
            client.raise_request_exception = False
            client.credentials(HTTP_AUTHORIZATION=header)
            response = client.get('/api/v1/Farm/?format=json')
            self.assertIn(response.status_code, (401, 403), (header, response.status_code))

    def test_a_page_with_the_sign_in_cookie_ignores_a_malformed_header(self):
        client = signed_in_client()
        response = client.get('/farms/', HTTP_AUTHORIZATION='Bearer')
        self.assertEqual(response.status_code, 200)


class BulkBodyShapeTests(ApiTestCase):
    def post_bulk(self, body):
        return self.client.post('/api/v1/bulk/animal-lactating-activities/?format=json', body, format='json')

    def test_a_body_of_the_wrong_shape_is_refused_with_400(self):
        for body in ({}, 'text', [{'animal': 'x', 'activities': []}], [{'animal': {}}], [{'activities': []}], [1]):
            response = self.post_bulk(body)
            self.assertEqual(response.status_code, 400, (body, response.status_code))
            self.assertIn('detail', response.json())

    def test_an_empty_list_is_still_fine(self):
        self.assertEqual(self.post_bulk([]).status_code, 201)
