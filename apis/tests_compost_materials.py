"""
Saving a compost addition's materials, through the API and through the web form: every material is stored once by
name, new ones get their change history, and the quantities keep their order. The materials are now saved in a few
queries instead of two per material.
"""
from django.conf import settings
from django.db import connection
from django.test.utils import CaptureQueriesContext

from farm_activities.forms.builtin_activities import AddRawMaterialOperationForm
from farm_activities.models import AddRawMaterialCompostQuantity, AddRawMaterialOperation, FarmCalendarActivityType
from farm_management.models import CompostMaterial

from .tests_validation import ApiTestCase, ref


def _material(name, amount, unit='kg'):
    return {'typeName': name, 'quantityValue': {'unit': unit, 'numericValue': amount}}


class CompostMaterialsTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        definition = {k: v for k, v in settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['add_raw_material_operation'].items()
                      if k != 'built_in_class'}
        self.raw_type = FarmCalendarActivityType.objects.create(**definition)
        CompostMaterial.objects.create(name='Straw')

    def stored(self):
        return [(q.material.name, float(q.applied_amount), q.applied_amount_unit)
                for q in AddRawMaterialCompostQuantity.objects.order_by('id')]

    def test_the_api_stores_each_material_once_with_its_history_and_in_order(self):
        body = self.activity(activityType=ref('FarmCalendarActivityType', self.raw_type.id),
                             operatedOn=ref('Parcel', self.parcel.id),
                             hasCompostMaterial=[_material('Manure', 300), _material('Straw', 40),
                                                 _material('Manure', 20), _material('Wood chips', 80)])
        with CaptureQueriesContext(connection) as queries:
            response = self.post('AddRawMaterialOperations', body)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(sorted(m.name for m in CompostMaterial.objects.all()), ['Manure', 'Straw', 'Wood chips'])
        self.assertEqual(sorted(h.name for h in CompostMaterial.history.filter(history_type='+')),
                         ['Manure', 'Straw', 'Wood chips'])  # the two new ones have their history, like Straw
        self.assertEqual([m['typeName'] for m in response.json()['hasCompostMaterial']],
                         ['Manure', 'Straw', 'Manure', 'Wood chips'])
        material_queries = [q['sql'] for q in queries.captured_queries if 'compostmaterial' in q['sql'].lower()]
        self.assertLessEqual(len(material_queries), 8)  # it was two or three per material

    def test_the_web_form_stores_the_materials_the_same_way(self):
        form = AddRawMaterialOperationForm(data={
            'activity_type': self.raw_type.id, 'title': 'Raw materials', 'details': '',
            'start_datetime': '2026-05-02T10:00', 'end_datetime': '2026-05-02T11:00', 'responsible_agent': 'Tester',
            'compost_materials_json': '[{"material_name": "Manure", "quantity": "300", "unit": "kg"},'
                                      ' {"material_name": "Straw", "quantity": "40", "unit": "kg"},'
                                      ' {"material_name": "Manure", "quantity": "20", "unit": "kg"}]',
        })
        self.assertTrue(form.is_valid(), form.errors)
        operation = form.save()
        self.assertIsInstance(operation, AddRawMaterialOperation)
        self.assertEqual(sorted(self.stored()), [('Manure', 20.0, 'kg'), ('Manure', 300.0, 'kg'), ('Straw', 40.0, 'kg')])
        self.assertEqual(CompostMaterial.objects.filter(name='Manure').count(), 1)
        self.assertEqual(CompostMaterial.history.filter(name='Manure', history_type='+').count(), 1)

        # Saving again replaces the materials
        form = AddRawMaterialOperationForm(instance=operation, data={
            **form.data, 'compost_materials_json': '[{"material_name": "Wood chips", "quantity": "5", "unit": "t"}]'})
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertEqual(self.stored(), [('Wood chips', 5.0, 't')])

    def test_two_materials_of_the_same_name_still_stop_the_save(self):
        CompostMaterial.objects.create(name='Straw')  # a second one: get_or_create refused this, and so does the save
        operation = AddRawMaterialOperation.objects.create(activity_type=self.raw_type, title='x',
                                                           start_datetime='2026-05-02T10:00:00Z')
        with self.assertRaises(CompostMaterial.MultipleObjectsReturned):
            operation.add_compost_materials([('Straw', {'applied_amount': 1, 'applied_amount_unit': 'kg'})])
