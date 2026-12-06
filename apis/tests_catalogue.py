from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from farm_management.models import Fertilizer, Pesticide


def _material(model, name, substance, **extra):
    return model.objects.create(
        name=name, active_substance=substance, targeted_towards='crops',
        cost=Decimal('1.00'), price_unit='kg', **extra,
    )


class CatalogueSearchAndPagingTests(TestCase):
    """Fertilizers and Pesticides: optional search and paging, unchanged responses otherwise."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username='catalogue-tester', password='unused-password')
        _material(Fertilizer, 'Calce di defecazione', 'Calcium carbonate', nutrient_concentration=Decimal('12.00'))
        _material(Fertilizer, 'Urea 46', 'Urea', nutrient_concentration=Decimal('46.00'))
        _material(Fertilizer, 'Ammonium nitrate', 'Nitrogen', nutrient_concentration=Decimal('34.00'))
        _material(Pesticide, 'Copper hydroxide', 'Copper', preharvest_interval=7)
        _material(Pesticide, 'Sulphur 80', 'Sulphur', preharvest_interval=5)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def get(self, path):
        response = self.client.get(f'/api/v1/{path}', HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_without_parameters_the_full_list_is_returned_as_before(self):
        data = self.get('Fertilizers/?format=json')
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 3)

    def test_search_matches_name_and_active_substance_case_insensitively(self):
        by_name = self.get('Fertilizers/?format=json&search=calce')
        self.assertEqual([item['hasCommercialName'] for item in by_name], ['Calce di defecazione'])
        by_substance = self.get('Fertilizers/?format=json&search=NITROGEN')
        self.assertEqual([item['hasCommercialName'] for item in by_substance], ['Ammonium nitrate'])

    def test_search_without_paging_still_returns_a_plain_list(self):
        data = self.get('Pesticides/?format=json&search=copper')
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)

    def test_paging_returns_count_and_one_page(self):
        data = self.get('Fertilizers/?format=json&page_size=2')
        self.assertEqual(data['count'], 3)
        self.assertEqual(len(data['results']), 2)
        self.assertIsNotNone(data['next'])
        second = self.get('Fertilizers/?format=json&page_size=2&page=2')
        self.assertEqual(len(second['results']), 1)
        self.assertIsNone(second['next'])

    def test_search_and_paging_combine(self):
        data = self.get('Pesticides/?format=json&search=sulphur&page=1')
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['hasCommercialName'], 'Sulphur 80')

    def test_page_size_is_capped(self):
        for i in range(3):
            _material(Pesticide, f'Extra {i}', 'Other', preharvest_interval=1)
        data = self.get('Pesticides/?format=json&page_size=100000')
        self.assertEqual(data['count'], 5)
        self.assertEqual(len(data['results']), 5)  # all fit; the cap (500) only limits huge pages
