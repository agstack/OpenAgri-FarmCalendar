"""The material catalogues reach the pages a page at a time: the list pages' tables read from the table views,
the activity forms search the autocomplete views, and neither page embeds the whole catalogue."""
import datetime

from django.test import TestCase

from apis.tests_sign_in import signed_in_client
from farm_activities.forms import FertilizationOperationForm
from farm_activities.models import FertilizationOperation
from farm_management.management.commands.initial_setup import Command as InitialSetup
from farm_management.models import Farm, FarmParcel, Fertilizer, Pesticide


def table_query(**extra):
    """A DataTables request for the first column, as the page sends it."""
    query = {'draw': 3, 'start': 0, 'length': 50, 'columns[0][data]': 'fields.name', 'order[0][column]': 0,
             'order[0][dir]': 'asc'}
    query.update(extra)
    return query


class TableViewTests(TestCase):
    def setUp(self):
        for name in ('Zeta', 'Alpha', 'Mid'):
            Fertilizer.objects.create(name=name, cost=1, active_substance='urea', targeted_towards='wheat')
        self.client = signed_in_client()

    def test_a_page_of_rows_in_the_shape_the_table_was_built_on(self):
        body = self.client.get('/fertilizers/table/', table_query(length=2)).json()
        self.assertEqual((body['draw'], body['recordsTotal'], body['recordsFiltered']), (3, 3, 3))
        self.assertEqual([row['fields']['name'] for row in body['data']], ['Alpha', 'Mid'])
        self.assertEqual(set(body['data'][0]), {'pk', 'fields'})
        self.assertIn('status', body['data'][0]['fields'])

    def test_the_search_box_and_the_order_are_applied_on_the_server(self):
        body = self.client.get('/fertilizers/table/', table_query(**{'search[value]': 'zet'})).json()
        self.assertEqual(body['recordsFiltered'], 1)
        self.assertEqual(body['recordsTotal'], 3)
        self.assertEqual(body['data'][0]['fields']['name'], 'Zeta')
        body = self.client.get('/fertilizers/table/', table_query(**{'order[0][dir]': 'desc'})).json()
        self.assertEqual([row['fields']['name'] for row in body['data']], ['Zeta', 'Mid', 'Alpha'])

    def test_a_bad_column_or_page_size_falls_back_instead_of_failing(self):
        body = self.client.get('/fertilizers/table/', table_query(**{'columns[0][data]': 'fields.cost', 'length': 'x',
                                                                     'start': '-5'})).json()
        self.assertEqual([row['fields']['name'] for row in body['data']], ['Alpha', 'Mid', 'Zeta'])


class AutocompleteTests(TestCase):
    def setUp(self):
        for n in range(1, 36):
            Pesticide.objects.create(name=f'Copper {n:02d}', cost=1, active_substance='copper', targeted_towards='mildew')
        self.sulphur = Pesticide.objects.create(name='Sulphur', cost=1, active_substance='sulphur',
                                                targeted_towards='powdery mildew')
        self.client = signed_in_client()

    def test_matches_come_a_page_at_a_time_in_select2_format(self):
        body = self.client.get('/pesticides/autocomplete/', {'q': 'copper'}).json()
        self.assertEqual(len(body['results']), 30)
        self.assertTrue(body['pagination']['more'])
        body = self.client.get('/pesticides/autocomplete/', {'q': 'copper', 'page': 2}).json()
        self.assertEqual(len(body['results']), 5)
        self.assertFalse(body['pagination']['more'])

    def test_every_word_must_match_the_name_substance_or_target(self):
        body = self.client.get('/pesticides/autocomplete/', {'q': 'powdery sulph'}).json()
        self.assertEqual([(r['id'], r['text']) for r in body['results']], [(str(self.sulphur.pk), str(self.sulphur))])
        self.assertEqual(self.client.get('/pesticides/autocomplete/', {'q': 'powdery copper'}).json()['results'], [])


class PagesDoNotEmbedTheCatalogueTests(TestCase):
    def setUp(self):
        InitialSetup().setup_initial_data()
        self.fertilisers = [Fertilizer.objects.create(name=f'Catalogue entry {n}', cost=1) for n in range(3)]
        parcel = FarmParcel.objects.create(identifier='Parcel 1', farm=Farm.objects.create(name='Farm'),
                                           parcel_type='arable')
        self.operation = FertilizationOperation.objects.create(
            title='Spring feed', start_datetime=datetime.datetime(2026, 4, 2, 10, tzinfo=datetime.timezone.utc),
            parcel=parcel, applied_amount=10, applied_amount_unit='kg', fertilizer=self.fertilisers[0])
        self.client = signed_in_client()

    def test_the_list_page_sends_the_table_to_the_table_view(self):
        response = self.client.get('/fertilizers/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(response.context['data_url']), '/fertilizers/table/')
        self.assertNotIn('Catalogue entry', response.content.decode())

    def test_the_edit_form_renders_only_the_chosen_fertiliser_and_the_search_url(self):
        page = self.client.get(f'/activities/{self.operation.id}/').content.decode()
        self.assertIn('Catalogue entry 0', page)
        self.assertNotIn('Catalogue entry 1', page)
        self.assertIn('data-autocomplete-light-url="/fertilizers/autocomplete/"', page)

    def test_the_register_form_renders_no_fertiliser_at_all(self):
        page = self.client.get(f'/register-activity/{self.operation.activity_type.name}').content.decode()
        self.assertEqual(page.count('Catalogue entry'), 0)
        self.assertIn('data-autocomplete-light-url="/fertilizers/autocomplete/"', page)

    def test_a_chosen_fertiliser_still_saves(self):
        form = FertilizationOperationForm(instance=self.operation, data={
            'title': 'Spring feed', 'start_datetime': '2026-04-02T10:00', 'activity_type': self.operation.activity_type.pk,
            'parcel': self.operation.parcel.pk, 'applied_amount': '12', 'applied_amount_unit': 'kg',
            'fertilizer': self.fertilisers[2].pk})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().fertilizer, self.fertilisers[2])
