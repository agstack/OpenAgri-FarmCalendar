"""
A type, parcel, farm or crop that calendar entries still use cannot be deleted through the API: the answer is
409 and everything stays. One that nothing uses can. Deleting a type used to take every entry of that type with
it, for every farm, and the start-up command then re-created the type, so nothing showed what had happened.
"""
from farm_activities.models import FarmCalendarActivity, FarmCalendarActivityType
from farm_management.models import Farm, FarmParcel

from .tests_validation import ApiTestCase


class ProtectedDeleteTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.entry = FarmCalendarActivity.objects.create(
            activity_type=self.activity_type, title='Watering', parcel=self.parcel)

    def delete(self, endpoint, obj_id):
        return self.client.delete(f'/api/v1/{endpoint}/{obj_id}/?format=json')

    def test_a_type_in_use_is_kept_and_the_deletion_refused(self):
        response = self.delete('FarmCalendarActivityTypes', self.activity_type.id)

        self.assertEqual(response.status_code, 409, response.content)
        self.assertIn('used by 1 record', response.json()['detail'])
        self.assertTrue(FarmCalendarActivityType.objects.filter(pk=self.activity_type.pk).exists())
        self.assertTrue(FarmCalendarActivity.objects.filter(pk=self.entry.pk).exists())

    def test_a_parcel_in_use_and_its_farm_are_kept(self):
        self.assertEqual(self.delete('FarmParcels', self.parcel.id).status_code, 409)
        self.assertEqual(self.delete('Farm', self.farm.id).status_code, 409)

        self.assertTrue(FarmParcel.objects.filter(pk=self.parcel.pk).exists())
        self.assertTrue(Farm.objects.filter(pk=self.farm.pk).exists())
        self.assertTrue(FarmCalendarActivity.objects.filter(pk=self.entry.pk).exists())

    def test_what_nothing_uses_can_still_be_deleted(self):
        unused_type = FarmCalendarActivityType.objects.create(name='Unused')
        empty_parcel = FarmParcel.objects.create(identifier='Empty', farm=self.farm, parcel_type='arable')

        self.assertEqual(self.delete('FarmCalendarActivityTypes', unused_type.id).status_code, 204)
        self.assertEqual(self.delete('FarmParcels', empty_parcel.id).status_code, 204)
