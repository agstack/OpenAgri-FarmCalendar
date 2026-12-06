import datetime

from django.conf import settings

from farm_activities.models import (
    AnimalActivity, AnimalLactatingActivity, FarmCalendarActivity, FarmCalendarActivityType, IrrigationOperation,
    Observation,
)
from farm_management.models import AgriculturalMachine, FarmAnimal, FarmCrop, FarmParcel

from .tests_validation import ApiTestCase, ref

START = '2026-05-02T10:00:00Z'
EARLIER = '2026-05-02T09:00:00Z'
LATER = '2026-05-02T11:00:00Z'


class ActivityRulesTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.other_parcel = FarmParcel.objects.create(identifier='Parcel 2', farm=self.farm, parcel_type='arable')
        self.crop = FarmCrop.objects.create(name='Wheat', species='wheat', parcel=self.parcel)
        self.other_crop = FarmCrop.objects.create(name='Barley', species='barley', parcel=self.other_parcel)

    def patch(self, endpoint, obj_id, body):
        return self.client.patch(f'/api/v1/{endpoint}/{obj_id}/?format=json', body, format='json')

    def observation(self, **fields):
        return {
            'activityType': ref('FarmCalendarActivityType', self.activity_type.id), 'title': 'Stage', 'details': '',
            'phenomenonTime': START, 'hasEndDatetime': None,
            'hasAgriParcel': ref('Parcel', self.parcel.id), 'isPartOfActivity': None,
            'hasResult': {'unit': None, 'hasValue': 'BBCH 65'}, 'observedProperty': 'Growth stage',
            **fields,
        }

    def area_observation(self, area):
        return self.observation(hasArea=area, hasResult={'unit': 'kg', 'hasValue': '5'}, observedProperty='Yield')

    def alert(self, **fields):
        return {
            'activityType': ref('FarmCalendarActivityType', self.activity_type.id), 'title': 'Frost', 'details': '',
            'severity': 'minor', 'hasAgriParcel': ref('Parcel', self.parcel.id),
            'validFrom': START, 'validTo': LATER, 'relatedObservation': None,
            **fields,
        }

    def planting(self, **fields):
        return self.activity(**{
            'hasAgriParcel': ref('Parcel', self.parcel.id), 'hasAgriCrop': ref('FarmCrop', self.crop.id),
            'hasAppliedAmount': {'unit': 'kg', 'numericValue': '20'}, **fields})

    def harvest(self, **fields):
        return self.activity(**{
            'hasAgriParcel': ref('Parcel', self.parcel.id), 'hasAgriCrop': ref('FarmCrop', self.crop.id),
            'productionAmount': {'unit': 'kg', 'hasValue': '100'}, **fields})

    def fertilisation(self, **fields):
        return self.activity(**{
            'operatedOn': ref('Parcel', self.parcel.id), 'usesFertilizer': None, 'hasApplicationMethod': 'spread',
            'hasAppliedAmount': {'unit': 'kg', 'numericValue': '10'}, **fields})


class EndNotBeforeStartTests(ActivityRulesTestCase):
    """An activity can't end before it starts; the end field gets the error."""

    def test_an_operation_ending_before_it_starts_is_refused(self):
        self.assertRefused(self.post('FertilizationOperations', self.fertilisation(
            hasStartDatetime=START, hasEndDatetime=EARLIER)), 'hasEndDatetime')

    def test_an_observation_ending_before_it_was_observed_is_refused(self):
        self.assertRefused(self.post('Observations', self.observation(hasEndDatetime=EARLIER)), 'hasEndDatetime')

    def test_an_alert_valid_to_before_valid_from_is_refused(self):
        self.assertRefused(self.post('Alerts', self.alert(validTo=EARLIER)), 'validTo')

    def test_ending_when_it_starts_or_later_or_without_an_end_is_fine(self):
        for end in (START, LATER, None):
            response = self.post('FarmCalendarActivities', self.activity(hasStartDatetime=START, hasEndDatetime=end))
            self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(self.post('Alerts', self.alert(validTo=START)).status_code, 201)

    def test_a_patch_is_checked_against_the_stored_start_and_end(self):
        response = self.post('FarmCalendarActivities', self.activity(hasStartDatetime=START, hasEndDatetime=LATER))
        activity_id = response.json()['@id'].split(':')[-1]
        self.assertRefused(self.patch('FarmCalendarActivities', activity_id, {'hasEndDatetime': EARLIER}),
                           'hasEndDatetime')
        self.assertRefused(self.patch('FarmCalendarActivities', activity_id,
                                      {'hasStartDatetime': '2026-05-02T12:00:00Z'}), 'hasEndDatetime')
        response = self.patch('FarmCalendarActivities', activity_id, {'hasStartDatetime': EARLIER})
        self.assertEqual(response.status_code, 200, response.content)

    def test_a_patch_of_the_observation_time_is_checked_against_the_stored_end(self):
        response = self.post('Observations', self.observation(hasEndDatetime=LATER))
        observation_id = response.json()['@id'].split(':')[-1]
        self.assertRefused(self.patch('Observations', observation_id, {'phenomenonTime': '2026-05-03T10:00:00Z'}),
                           'hasEndDatetime')

    def test_other_changes_to_an_activity_stored_with_its_dates_wrong_are_still_saved(self):
        activity = FarmCalendarActivity.objects.create(
            activity_type=self.activity_type, title='Old', parcel=self.parcel,
            start_datetime=datetime.datetime(2026, 5, 2, 10, tzinfo=datetime.timezone.utc),
            end_datetime=datetime.datetime(2026, 5, 2, 9, tzinfo=datetime.timezone.utc))
        response = self.patch('FarmCalendarActivities', activity.id, {'title': 'Renamed'})
        self.assertEqual(response.status_code, 200, response.content)


class AreaTests(ActivityRulesTestCase):
    """Areas can't be negative."""

    def test_a_negative_area_on_an_area_observation_is_refused(self):
        for endpoint in ('YieldPrediction', 'DiseaseDetection', 'VigorEstimation', 'SprayingRecommendation'):
            body = self.area_observation('-1')
            if endpoint == 'SprayingRecommendation':
                body['usesPesticide'] = None
            self.assertRefused(self.post(endpoint, body), 'hasArea')

    def test_a_negative_planting_or_harvest_area_is_refused(self):
        self.assertRefused(self.post('CropPlantingActivities', self.planting(hasArea='-0.5')), 'hasArea')
        self.assertRefused(self.post('CropHarvestActivities', self.harvest(hasArea='-3')), 'hasArea')

    def test_zero_and_positive_areas_are_saved(self):
        self.assertEqual(self.post('YieldPrediction', self.area_observation('0')).status_code, 201)
        response = self.post('CropPlantingActivities', self.planting(hasArea='2.5'))
        self.assertEqual(response.status_code, 201, response.content)
        response = self.post('CropHarvestActivities', self.harvest(hasArea=None))
        self.assertEqual(response.status_code, 201, response.content)


class SameParcelTests(ActivityRulesTestCase):
    """A crop, machine, animal or parent activity with a parcel must be on the activity's parcel."""

    def setUp(self):
        super().setUp()
        birth = datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc)
        self.animal = FarmAnimal.objects.create(species='cow', birth_date=birth, parcel=self.parcel)
        self.other_animal = FarmAnimal.objects.create(species='cow', birth_date=birth, parcel=self.other_parcel)
        machine = {'purchase_date': datetime.date(2020, 1, 1), 'manufacturer': 'M', 'model': 'X', 'seria_number': '1'}
        self.machine = AgriculturalMachine.objects.create(name='Tractor A', parcel=self.parcel, **machine)
        self.other_machine = AgriculturalMachine.objects.create(name='Tractor B', parcel=self.other_parcel, **machine)
        self.loose_machine = AgriculturalMachine.objects.create(name='Shared', parcel=None, **machine)

    def stored_activity(self, parcel):
        return FarmCalendarActivity.objects.create(
            activity_type=self.activity_type, title='Parent', parcel=parcel,
            start_datetime=datetime.datetime(2026, 5, 1, tzinfo=datetime.timezone.utc))

    def test_a_crop_from_another_parcel_is_refused(self):
        self.assertRefused(self.post('CropPlantingActivities', self.planting(
            hasAgriCrop=ref('FarmCrop', self.other_crop.id))), 'hasAgriCrop')
        self.assertRefused(self.post('CropGrowthStageObservations', self.observation(
            hasAgriCrop=ref('FarmCrop', self.other_crop.id))), 'hasAgriCrop')

    def test_a_crop_on_the_same_parcel_or_without_a_parcel_is_saved(self):
        self.assertEqual(self.post('CropPlantingActivities', self.planting()).status_code, 201)
        loose_crop = FarmCrop.objects.create(name='Oats', species='oats', parcel=None)
        response = self.post('CropPlantingActivities', self.planting(hasAgriCrop=ref('FarmCrop', loose_crop.id)))
        self.assertEqual(response.status_code, 201, response.content)

    def test_a_machine_from_another_parcel_is_refused(self):
        response = self.post('FertilizationOperations', self.fertilisation(usesAgriculturalMachinery=[
            ref('AgriculturalMachine', self.machine.id), ref('AgriculturalMachine', self.other_machine.id)]))
        self.assertRefused(response, 'usesAgriculturalMachinery')
        self.assertIn('Tractor B', str(response.json()['usesAgriculturalMachinery']))

    def test_machines_on_the_parcel_or_without_one_are_saved(self):
        response = self.post('FertilizationOperations', self.fertilisation(usesAgriculturalMachinery=[
            ref('AgriculturalMachine', self.machine.id), ref('AgriculturalMachine', self.loose_machine.id)]))
        self.assertEqual(response.status_code, 201, response.content)

    def test_an_animal_from_another_parcel_is_refused(self):
        body = self.activity(hasAgriParcel=ref('Parcel', self.parcel.id), hasAnimal=ref('FarmAnimal', self.other_animal.id))
        self.assertRefused(self.post('AnimalActivities', body), 'hasAnimal')
        body['hasAnimal'] = ref('FarmAnimal', self.animal.id)
        self.assertEqual(self.post('AnimalActivities', body).status_code, 201)

    def test_a_parent_activity_from_another_parcel_is_refused(self):
        parent = self.stored_activity(self.other_parcel)
        body = self.activity(hasAgriParcel=ref('Parcel', self.parcel.id),
                             isPartOfActivity=ref('FarmCalendarActivity', parent.id))
        self.assertRefused(self.post('FarmCalendarActivities', body), 'isPartOfActivity')
        body['isPartOfActivity'] = ref('FarmCalendarActivity', self.stored_activity(self.parcel).id)
        self.assertEqual(self.post('FarmCalendarActivities', body).status_code, 201)

    def test_an_alert_about_an_observation_on_another_parcel_is_refused(self):
        observation = Observation.objects.create(
            activity_type=self.activity_type, title='Frost', parcel=self.other_parcel, value='-2',
            observed_property='Temperature', start_datetime=datetime.datetime(2026, 5, 1, tzinfo=datetime.timezone.utc))
        self.assertRefused(self.post('Alerts', self.alert(relatedObservation=ref('Observation', observation.id))),
                           'relatedObservation')

    def test_moving_an_activity_to_another_parcel_checks_what_it_keeps(self):
        response = self.post('CropPlantingActivities', self.planting())
        activity_id = response.json()['@id'].split(':')[-1]
        self.assertRefused(self.patch('CropPlantingActivities', activity_id,
                                      {'hasAgriParcel': ref('Parcel', self.other_parcel.id)}), 'hasAgriCrop')
        response = self.patch('CropPlantingActivities', activity_id, {
            'hasAgriParcel': ref('Parcel', self.other_parcel.id), 'hasAgriCrop': ref('FarmCrop', self.other_crop.id)})
        self.assertEqual(response.status_code, 200, response.content)

    def test_an_activity_without_a_parcel_may_use_anything(self):
        body = self.activity(hasAgriParcel=None, hasAnimal=ref('FarmAnimal', self.other_animal.id))
        self.assertEqual(self.post('AnimalActivities', body).status_code, 201)


class AnimalActivityTypeTests(ActivityRulesTestCase):
    """Animal activities say what they are, as the other activities do."""

    def setUp(self):
        super().setUp()
        self.animal = FarmAnimal.objects.create(
            species='cow', birth_date=datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc), parcel=self.parcel)

    def test_animal_activities_have_their_own_type(self):
        start = datetime.datetime(2026, 5, 2, tzinfo=datetime.timezone.utc)
        activity = AnimalActivity.objects.create(
            activity_type=self.activity_type, parcel=self.parcel, animal=self.animal, start_datetime=start)
        lactation = AnimalLactatingActivity.objects.create(
            activity_type=self.activity_type, parcel=self.parcel, animal=self.animal, start_datetime=start,
            days_in_milk=10, lactation_number=2, control='Morning',
            **{f'{name}_amount': 1 for name in ('total_milk_yield', 'milk_yield', 'rcs', 'urea', 'fat', 'protein', 'dry_matter')},
            **{f'{name}_unit': 'kg' for name in ('total_milk_yield', 'milk_yield', 'rcs', 'urea', 'fat', 'protein', 'dry_matter')})
        response = self.client.get(f'/api/v1/AnimalActivities/{activity.id}/?format=json')
        self.assertEqual(response.json()['@type'], 'AnimalActivity')
        response = self.client.get(f'/api/v1/AnimalLactatingActivities/{lactation.id}/?format=json')
        self.assertEqual(response.json()['@type'], 'AnimalLactatingActivity')


class BuiltInActivityTypeTests(ActivityRulesTestCase):
    """A built-in activity saved without a type gets its built-in type by ID, even after it was renamed."""

    def irrigation(self):
        return IrrigationOperation(title='Water', parcel=self.parcel, applied_amount=5, applied_amount_unit='m3',
                                   start_datetime=datetime.datetime(2026, 5, 2, tzinfo=datetime.timezone.utc))

    def test_a_renamed_built_in_type_is_still_used(self):
        defaults = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['irrigation']
        FarmCalendarActivityType.objects.create(id=defaults['id'], name='Watering', category='activity')
        operation = self.irrigation()
        operation.save()
        self.assertEqual(str(operation.activity_type_id), defaults['id'])
        self.assertFalse(FarmCalendarActivityType.objects.filter(name=defaults['name']).exists())

    def test_a_missing_built_in_type_is_made_with_its_fixed_id(self):
        operation = self.irrigation()
        operation.save()
        defaults = settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['irrigation']
        self.assertEqual(str(operation.activity_type_id), defaults['id'])
        self.assertEqual(operation.activity_type.name, defaults['name'])
