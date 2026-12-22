"""API serializers for farm activities: the JSON-LD (OCSM) form of every activity type."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.apps import apps
from django.core.exceptions import ObjectDoesNotExist
from django.urls import reverse
from rest_framework import serializers

from farm_management.models import (
    Fertilizer,
    Pesticide,
    FarmParcel,
    FarmCrop,
    FarmAnimal,
    AgriculturalMachine
)

from farm_activities.models import (
    FarmCalendarActivityType,
    FarmCalendarActivity,
    Alert,
    FertilizationOperation,
    IrrigationOperation,
    CropProtectionOperation,Observation,
    CropStressIndicatorObservation,
    CropGrowthStageObservation,
    YieldPredictionObservation,
    DiseaseDetectionObservation,
    VigorEstimationObservation,
    SprayingRecommendationObservation,
    CompostOperation,
    AddRawMaterialOperation,
    AddRawMaterialCompostQuantity,
    CompostTurningOperation,
    AnimalActivity,
    AnimalLactatingActivity,
    CropPlantingActivity,
    CropHarvestActivity,
    StartCultivationActivity,
    EndCultivationActivity,
)

from .base import URNRelatedField, URNCharField
from ..schemas import generate_urn


def amount_field(**kwargs):
    """An amount stored in a DecimalField(max_digits=10, decimal_places=2) column: never negative."""
    return serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal(0), **kwargs)


def area_field(**kwargs):
    """An area stored in a DecimalField(max_digits=15, decimal_places=2) column: never negative."""
    return serializers.DecimalField(source='area', max_digits=15, decimal_places=2, min_value=Decimal(0), **kwargs)


def whole_number(value):
    """Validator that refuses a number with a fractional part; None passes.

    Used for counts (days in milk, lactation number) that are stored in decimal columns.
    """
    if value is not None and value != value.to_integral_value():
        raise serializers.ValidationError("Enter a whole number.")


def quantity_value_serializer_factory(unit_field, value_field, numeric=False, unit_nullable=True):
    """numeric: the value is stored in a number column (see amount_field); otherwise in a 255-character text column.

    unit_nullable: the unit column allows null; for the others null is refused (it would fail in the database).
    """

    class GenericQuantityValueFieldSerializer(serializers.Serializer):
        unit = serializers.CharField(source=unit_field, allow_null=unit_nullable, required=False, max_length=255)
        hasValue = (amount_field(source=value_field) if numeric
                    else serializers.CharField(source=value_field, max_length=255))


        def to_representation(self, instance):
            """Returns the value as a `QuantityValue` with `unit`, `hasValue` and an `@id` URN.

            The `@id` is a name-based UUID of the unit and value, so equal quantities share it.
            """
            value = getattr(instance, value_field)
            unit = getattr(instance, unit_field)
            uuid_orig_str = "".join([
                str(getattr(instance, unit_field, '')),
                str(getattr(instance, value_field, ''),)
            ])
            hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
            return {
                '@id': generate_urn('QuantityValue',obj_id=hash_uuid),
                '@type': 'QuantityValue',
                'unit': unit,
                'hasValue': value,
            }
    return GenericQuantityValueFieldSerializer


def observation_ref_quantity_value_serializer_factory(unit_field, value_field):
    """Makes a read-only field class that shows the value of a related observation as a `QuantityValue`.

    The field is given the related activity (e.g. an alert's `parent_activity`); `unit_field` and `value_field` name
    the observation's columns.
    """
    class ObservationQuantityValueFieldSerializer(serializers.Serializer):
        unit = serializers.CharField(allow_null=True, read_only=True, required=False)
        hasValue = serializers.CharField(allow_null=True, read_only=True, required=False)


        def to_representation(self, instance):
            """Returns the observation's value and unit as a `QuantityValue` with an `@id` URN.

            When the related activity is not an observation, it returns an empty object.
            """
            instanced_observation = None
            try:
                instanced_observation = instance.observation
            except Observation.DoesNotExist:
                return {}

            value = getattr(instanced_observation, value_field)
            unit = getattr(instanced_observation, unit_field)
            uuid_orig_str = "".join([
                str(getattr(instanced_observation, unit_field, '')),
                str(getattr(instanced_observation, value_field, ''),)
            ])
            hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
            return {
                '@id': generate_urn('QuantityValue',obj_id=hash_uuid),
                '@type': 'QuantityValue',
                'unit': unit,
                'hasValue': value,
            }
    return ObservationQuantityValueFieldSerializer


class FarmCalendarActivitySerializer(serializers.ModelSerializer):
    """Serializer for calendar activities of any type, and the base of the other activity serializers.

    References (activity type, parcel, machinery, parent activity) are objects with `@type` and an `@id` URN.
    Validation refuses an end before the start, and a crop, animal, machine or parent activity that is on a different
    parcel from the activity.
    """
    activityType = URNRelatedField(class_names=['FarmCalendarActivityType'], source='activity_type',
                                   queryset=FarmCalendarActivityType.objects.all())
    hasStartDatetime = serializers.DateTimeField(source='start_datetime')
    hasEndDatetime = serializers.DateTimeField(source='end_datetime', allow_null=True, required=False)

    responsibleAgent = serializers.CharField(source='responsible_agent', allow_null=True, required=False)

    # May be left out: an activity without machinery.
    usesAgriculturalMachinery = URNRelatedField(class_names=['AgriculturalMachine'], source='agricultural_machinery',
                                                many=True, required=False, queryset=AgriculturalMachine.objects.all())

    hasAgriParcel = URNRelatedField(
        source='parcel',
        class_names=['Parcel'],
        queryset=FarmParcel.active_objects.all(),
        allow_null=True, required=False
    )

    isPartOfActivity = URNRelatedField(
        class_names=['FarmCalendarActivity'],
        queryset=FarmCalendarActivity.objects.all(),
        source='parent_activity',
        allow_null=True,
        required=False
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = FarmCalendarActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity'
        ]

    # What an activity can refer to that has a parcel of its own: it must be on the activity's parcel
    # (anything without a parcel may be used anywhere).
    SAME_PARCEL_MESSAGES = {
        'crop': "This crop is on a different parcel from the activity.",
        'animal': "This animal is on a different parcel from the activity.",
        'agricultural_machinery': 'Machine "{name}" is on a different parcel from the activity.',
        'parent_activity': "That {kind} is on a different parcel from this one.",
    }

    def to_representation(self, instance):
        """Adds `@type` `FarmCalendarActivity` and an `@id` URN named after the model class, in place of `id`."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'FarmCalendarActivity',
            '@id': generate_urn(instance.__class__.__name__, obj_id=representation.pop('id')),
            **representation
        }

        return json_ld_representation

    def _writable_field_name(self, source):
        """The name a request gives the model field `source` here, e.g. 'hasEndDatetime', or 'validTo' on alerts."""
        for name, field in self.fields.items():
            if field.source == source and not field.read_only and not isinstance(field, serializers.BaseSerializer):
                return name
        return None

    def _value_to_save(self, attrs, source):
        """The value sent, or for a field that wasn't sent (e.g. in a PATCH) the stored one."""
        if source in attrs:
            return attrs[source]
        if self.instance is None:
            return None
        if source == 'agricultural_machinery':
            return list(self.instance.agricultural_machinery.all())
        return getattr(self.instance, source, None)

    def _end_before_start_errors(self, attrs):
        start_name = self._writable_field_name('start_datetime')
        end_name = self._writable_field_name('end_datetime')
        # Checked only when a date is sent, so other changes to an activity saved earlier with its dates
        # the wrong way round are still accepted.
        if not (start_name and end_name and {'start_datetime', 'end_datetime'} & attrs.keys()):
            return {}
        start = self._value_to_save(attrs, 'start_datetime')
        end = self._value_to_save(attrs, 'end_datetime')
        if start is None or end is None or end >= start:
            return {}
        return {end_name: [f"The end can't be before the start ({start_name})."]}

    def _other_parcel_errors(self, attrs):
        parcel = self._value_to_save(attrs, 'parcel')
        if parcel is None:
            return {}
        errors = {}
        for source, message in self.SAME_PARCEL_MESSAGES.items():
            name = self._writable_field_name(source)
            # Checked only when the parcel or this reference is sent, so other changes to an activity
            # saved earlier with such a mismatch are still accepted.
            if name is None or not ({'parcel', source} & attrs.keys()):
                continue
            value = self._value_to_save(attrs, source)
            for item in value if isinstance(value, (list, tuple)) else [value]:
                item_parcel_id = getattr(item, 'parcel_id', None)
                if item_parcel_id is not None and item_parcel_id != parcel.pk:
                    errors.setdefault(name, []).append(message.format(
                        name=getattr(item, 'name', ''),
                        kind='observation' if name == 'relatedObservation' else 'activity',
                    ))
        return errors

    def validate(self, attrs):
        """Refuses an end before the start, and references to items on a different parcel from the activity.

        The errors are given under the field names of the request. Each check runs only when one of its fields is
        sent, so other changes to an activity saved earlier with such a problem are still accepted.
        """
        attrs = super().validate(attrs)
        errors = {**self._end_before_start_errors(attrs), **self._other_parcel_errors(attrs)}
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class FarmCalendarActivityTypeSerializer(serializers.ModelSerializer):
    """Serializer for activity types: name, description, category, colours and the read-only `activity_endpoint`."""
    activity_endpoint = serializers.SerializerMethodField(
        allow_null=True, required=False,
        read_only=True,
        help_text="The farm activitie API endpoint with the specific details of this activity type."
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = FarmCalendarActivityType

        fields = [
            'id',
            'name', 'description', 'category',
            'background_color', 'border_color', 'text_color',
            'activity_endpoint',
        ]

    def _get_reverse_for_built_in_activity(self, obj):
        for val in settings.DEFAULT_CALENDAR_ACTIVITY_TYPES.values():
            if str(obj.pk) == str(val['id']):
                built_in_class = val.get('built_in_class')
                app_label, model_name = built_in_class.split('.')
                built_in_model = apps.get_model(app_label=app_label, model_name=model_name)
                model_name = built_in_model._meta.model_name
                return reverse(f'{model_name}-list', args=[settings.SHORT_API_VERSION])
        return None

    def get_activity_endpoint(self, obj):
        """Returns the API list path for activities of this type.

        A built-in type points to its own list (e.g. the irrigation operations); any other type to the activity,
        observation or alert list, by its category.
        """
        built_in_reverse = self._get_reverse_for_built_in_activity(obj)
        if built_in_reverse:
            return built_in_reverse

        if obj.category == FarmCalendarActivityType.ActivityCategoryChoices.ACTIVITY:
            return reverse('farmcalendaractivity-list', args=[settings.SHORT_API_VERSION])
        elif obj.category == FarmCalendarActivityType.ActivityCategoryChoices.OBSERVATION:
            return reverse('observation-list', args=[settings.SHORT_API_VERSION])
        elif obj.category == FarmCalendarActivityType.ActivityCategoryChoices.ALERT:
            return reverse('alert-list', args=[settings.SHORT_API_VERSION])

        return reverse('farmcalendaractivity-list', args=[settings.SHORT_API_VERSION])

    def to_representation(self, instance):
        """Adds `@type` `FarmActivityType` and an `@id` URN in place of `id`."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'FarmActivityType',
            '@id': generate_urn('FarmActivityType', obj_id=representation.pop('id')),
            **representation
        }

        return json_ld_representation


class AppliedAmmountFieldSerializer(serializers.Serializer):
    """An applied amount and its unit as a nested `QuantityValue` with `unit` and `numericValue`.

    The amount can't be negative.
    """
    unit = serializers.CharField(source='applied_amount_unit', max_length=255)
    numericValue = amount_field(source='applied_amount')


    def to_representation(self, instance):
        """Returns the amount as a `QuantityValue` with an `@id` URN derived from the unit and amount."""
        uuid_orig_str = "".join([
            str(getattr(instance, 'applied_amount_unit', '')),
            str(getattr(instance, 'applied_amount', ''),)
        ])
        hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
        return {
            '@id': generate_urn('QuantityValue',obj_id=hash_uuid),
            '@type': 'QuantityValue',
            'unit': instance.applied_amount_unit,
            'numericValue': instance.applied_amount,
        }

class GenericOperationSerializer(FarmCalendarActivitySerializer):
    """Base of the operation serializers: adds `hasAppliedAmount` and `operatedOn`, the parcel (required)."""
    hasAppliedAmount = AppliedAmmountFieldSerializer(source='*')

    operatedOn = URNRelatedField(
        class_names=['Parcel'],
        queryset=FarmParcel.active_objects.all(),
        source='parcel'
    )

class FertilizationOperationSerializer(GenericOperationSerializer):
    """Serializer for fertilisation operations: applied amount, application method and fertiliser (`usesFertilizer`)."""
    usesFertilizer = URNRelatedField(
        class_names=['Fertilizer'],
        queryset=Fertilizer.objects.all(),
        source='fertilizer',
        allow_null=True
    )
    hasApplicationMethod = serializers.CharField(source='application_method', allow_null=True, max_length=255)
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = FertilizationOperation

        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAppliedAmount', 'hasApplicationMethod',
            'usesFertilizer', 'operatedOn',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `FertilizationOperation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'FertilizationOperation'})
        json_ld_representation = representation

        return json_ld_representation


class IrrigationOperationSerializer(GenericOperationSerializer):
    """Serializer for irrigation operations: applied amount and irrigation system (`usesIrrigationSystem`).

    Also used under a compost operation (`CompostOperations/<id>/...`), where a new one becomes part of that compost
    operation.
    """
    usesIrrigationSystem = serializers.ChoiceField(
        choices=IrrigationOperation.IrrigationSystemChoices.choices,
        source='irrigation_system'
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = IrrigationOperation

        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAppliedAmount',
            'usesIrrigationSystem', 'operatedOn',
            'isPartOfActivity',
        ]


    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `IrrigationOperation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'IrrigationOperation'})
        json_ld_representation = representation

        return json_ld_representation


    def create(self, validated_data):
        """Creates the operation; under a compost operation's URL it becomes part of that compost operation."""
        if self.context['view'].kwargs.get('compost_operation_pk'):
            validated_data['parent_activity'] = CompostOperation.objects.get(
                pk=self.context['view'].kwargs.get('compost_operation_pk'))

        return super().create(validated_data)


class CropProtectionOperationSerializer(GenericOperationSerializer):
    """Serializer for crop protection operations: applied amount and pesticide (`usesPesticide`)."""
    usesPesticide = URNRelatedField(
        class_names=['Pesticide'],
        queryset=Pesticide.objects.all(),
        source='pesticide',
        allow_null=True
    )
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CropProtectionOperation
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAppliedAmount',
            'usesPesticide', 'operatedOn',
            'isPartOfActivity',
        ]


    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CropProtectionOperation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'CropProtectionOperation'})
        json_ld_representation = representation

        return json_ld_representation


class MadeBySensorFieldSerializer(serializers.Serializer):
    """An observation's sensor id as a nested `Sensor` object with `name`."""
    name = serializers.CharField(source='sensor_id', allow_null=True, max_length=255)

    def to_representation(self, instance):
        """Returns the sensor as a `Sensor` with an `@id` URN derived from its id; an empty object without one."""
        uuid_orig_str = getattr(instance, 'sensor_id', '')
        if uuid_orig_str is None or uuid_orig_str == '':
            return {}
        hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
        return {
            '@id': generate_urn('Sensor',obj_id=hash_uuid),
            '@type': 'Sensor',
            'name': instance.sensor_id,
        }

class ObservationSerializer(FarmCalendarActivitySerializer):
    """Serializer for observations: observed property, result (`hasResult`), sensor and parcel.

    `phenomenonTime` is the start time; the result's value is text. Also used under a compost operation
    (`CompostOperations/<id>/...`), where a new one becomes part of that compost operation.
    """
    phenomenonTime = serializers.DateTimeField(source='start_datetime')
    observedProperty = serializers.CharField(source='observed_property', max_length=255)
    hasResult = quantity_value_serializer_factory('value_unit', 'value')(source='*')
    madeBySensor = MadeBySensorFieldSerializer(source='*', allow_null=True, required=False)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = Observation
        fields = [
            'id',
            'activityType',
            'title', 'details',
            'phenomenonTime',
            'hasEndDatetime',
            'hasAgriParcel',
            'madeBySensor',
            # 'responsibleAgent', 'usesAgriculturalMachinery',
            'hasResult',
            'observedProperty',
            'isPartOfActivity',
        ]


    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `Observation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'Observation'})
        json_ld_representation = representation

        return json_ld_representation


    def create(self, validated_data):
        """Creates the observation; under a compost operation's URL it becomes part of that compost operation."""
        if self.context['view'].kwargs.get('compost_operation_pk'):
            validated_data['parent_activity'] = CompostOperation.objects.get(
                pk=self.context['view'].kwargs.get('compost_operation_pk'))

        return super().create(validated_data)



class AlertSerializer(FarmCalendarActivitySerializer):
    """Serializer for alerts: severity, validity period (`validFrom`, `validTo`) and related observation.

    `relatedObservation` is stored as the parent activity; `dateIssued` and `quantityValue` show that observation's
    start time and value. Alerts have no `isPartOfActivity`.
    """
    validFrom = serializers.DateTimeField(source='start_datetime')
    validTo = serializers.DateTimeField(source='end_datetime')
    dateIssued = serializers.DateTimeField(source='parent_activity.start_datetime', allow_null=True, read_only=True,
                                           required=False)
    isPartOfActivity = None
    relatedObservation = URNRelatedField(
        class_names=['Observation'],
        queryset=Observation.objects.all(),
        source='parent_activity',
        allow_null=True
    )
    quantityValue = observation_ref_quantity_value_serializer_factory('value_unit', 'value')(
        source='parent_activity', required=False)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = Alert
        fields = [
            'id',
            'activityType',
            'title', 'details',
            'severity',
            'hasAgriParcel',
            'validFrom',
            'validTo',
            'dateIssued',
            'quantityValue',
            'relatedObservation',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `Alert`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'Alert'})
        json_ld_representation = representation
        return json_ld_representation


class CropStressIndicatorObservationSerializer(ObservationSerializer):
    """Serializer for crop stress indicator observations: an observation of a crop (`hasAgriCrop`)."""
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CropStressIndicatorObservation
        fields = [
            'id',
            'activityType', 'title', 'details',
            'phenomenonTime',
            'hasEndDatetime',
            'madeBySensor',
            'hasAgriParcel',
            # 'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAgriCrop',
            'hasResult',
            'observedProperty',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CropStressIndicatorObservation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'CropStressIndicatorObservation'})
        json_ld_representation = representation

        return json_ld_representation


class CropGrowthStageObservationSerializer(ObservationSerializer):
    """Serializer for crop growth stage observations: an observation of a crop (`hasAgriCrop`)."""
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CropGrowthStageObservation
        fields = [
            'id',
            'activityType', 'title', 'details',
            'phenomenonTime',
            'hasEndDatetime',
            'madeBySensor',
            # 'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAgriParcel',
            'hasAgriCrop',
            'hasResult',
            'observedProperty',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CropGrowthStageObservation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'CropGrowthStageObservation'})
        json_ld_representation = representation

        return json_ld_representation



class BaseParcelAreaObservationSerializer(ObservationSerializer):
    """Base of the observations that cover an area of a parcel: adds `hasArea`, which can't be negative."""
    hasArea = area_field()

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        fields = [
            'id',
            'activityType', 'title', 'details',
            'phenomenonTime',
            'hasEndDatetime',
            'madeBySensor',
            'hasAgriParcel',
            'hasArea',
            'hasResult',
            'observedProperty',
            'isPartOfActivity',
        ]


class YieldPredictionObservationSerializer(BaseParcelAreaObservationSerializer):
    """Serializer for yield predictions: an observation that covers an area of a parcel (`hasArea`)."""
    class Meta(BaseParcelAreaObservationSerializer.Meta):
        """The model the serializer is built on and the fields it shows."""
        model = YieldPredictionObservation

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `YieldPrediction`.

        The `@id` URN keeps the model name, YieldPredictionObservation.
        """
        representation = super().to_representation(instance)
        representation.update({'@type': 'YieldPrediction'})
        json_ld_representation = representation

        return json_ld_representation


class DiseaseDetectionObservationSerializer(BaseParcelAreaObservationSerializer):
    """Serializer for disease detections: an observation that covers an area of a parcel (`hasArea`)."""
    class Meta(BaseParcelAreaObservationSerializer.Meta):
        """The model the serializer is built on and the fields it shows."""
        model = DiseaseDetectionObservation

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `DiseaseDetection`.

        The `@id` URN keeps the model name, DiseaseDetectionObservation.
        """
        representation = super().to_representation(instance)
        representation.update({'@type': 'DiseaseDetection'})
        json_ld_representation = representation

        return json_ld_representation


class VigorEstimationObservationSerializer(BaseParcelAreaObservationSerializer):
    """Serializer for vigour estimations: an observation that covers an area of a parcel (`hasArea`)."""
    class Meta(BaseParcelAreaObservationSerializer.Meta):
        """The model the serializer is built on and the fields it shows."""
        model = VigorEstimationObservation

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `VigorEstimation`.

        The `@id` URN keeps the model name, VigorEstimationObservation.
        """
        representation = super().to_representation(instance)
        representation.update({'@type': 'VigorEstimation'})
        json_ld_representation = representation

        return json_ld_representation


class SprayingRecommendationObservationSerializer(BaseParcelAreaObservationSerializer):
    """Serializer for spraying recommendations: an observation that covers an area of a parcel (`hasArea`).

    It also refers to a pesticide (`usesPesticide`).
    """
    usesPesticide = URNRelatedField(
        class_names=['Pesticide'],
        queryset=Pesticide.objects.all(),
        source='pesticide',
        allow_null=True
    )
    class Meta(BaseParcelAreaObservationSerializer.Meta):
        """The model the serializer is built on and the fields it shows."""
        model = SprayingRecommendationObservation
        fields = BaseParcelAreaObservationSerializer.Meta.fields + ['usesPesticide']

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `SprayingRecommendation`.

        The `@id` URN keeps the model name, SprayingRecommendationObservation.
        """
        representation = super().to_representation(instance)
        representation.update({'@type': 'SprayingRecommendation'})
        json_ld_representation = representation

        return json_ld_representation


class AddRawMaterialCompostQuantitySerializer(serializers.ModelSerializer):
    """One raw material added to compost: the material's name (`typeName`) and quantity (`quantityValue`)."""
    quantityValue = AppliedAmmountFieldSerializer(source='*')
    typeName = serializers.CharField(source='material.name', max_length=100)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = AddRawMaterialCompostQuantity
        fields = [
            'id',
            'typeName',
            'quantityValue',
        ]

    def to_representation(self, instance):
        """Adds `@type` `CompostMaterial` and an `@id` URN in place of `id` (the quantity's id, not the material's)."""
        representation = super().to_representation(instance)
        json_ld_representation = {
            '@type': 'CompostMaterial',
            '@id': generate_urn('CompostMaterial', obj_id=representation.pop('id')),
            **representation
        }
        return json_ld_representation


class AddRawMaterialOperationSerializer(GenericOperationSerializer):
    """Serializer for adding raw materials to compost: the materials and their quantities (`hasCompostMaterial`).

    Also used under a compost operation (`CompostOperations/<id>/...`), where a new one becomes part of that compost
    operation.
    """
    hasCompostMaterial = AddRawMaterialCompostQuantitySerializer(source='addrawmaterialcompostquantity_set', many=True)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = AddRawMaterialOperation

        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'operatedOn',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'hasCompostMaterial',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `AddRawMaterialOperation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'AddRawMaterialOperation'})
        json_ld_representation = representation

        return json_ld_representation



    def create(self, validated_data):
        """Creates the operation and its material quantities; materials not known yet by name are created.

        Under a compost operation's URL the new operation becomes part of that compost operation.
        """
        if self.context['view'].kwargs.get('compost_operation_pk'):
            validated_data['parent_activity'] = CompostOperation.objects.get(
                pk=self.context['view'].kwargs.get('compost_operation_pk'))

        compost_data = validated_data.pop('addrawmaterialcompostquantity_set', [])
        operation = super().create(validated_data)
        operation.add_compost_materials([(compost.pop('material')['name'], compost) for compost in compost_data])
        return operation

    def update(self, instance, validated_data):
        """Updates the operation; when `hasCompostMaterial` is sent, that list replaces the stored materials."""
        # Left out of the request (a PATCH of other fields): the stored materials stay as they are.
        compost_data = validated_data.pop('addrawmaterialcompostquantity_set', None)
        instance = super().update(instance, validated_data)
        if compost_data is None:
            return instance

        instance.addrawmaterialcompostquantity_set.all().delete()
        instance.add_compost_materials([(compost.pop('material')['name'], compost) for compost in compost_data])
        return instance


class CompostTurningOperationSerializer(GenericOperationSerializer):
    """Serializer for compost turning operations: the common activity fields and `operatedOn`, the parcel.

    Also used under a compost operation (`CompostOperations/<id>/...`), where a new one becomes part of that compost
    operation.
    """
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CompostTurningOperation

        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'operatedOn',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CompostTurningOperation`."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'CompostTurningOperation'})
        json_ld_representation = representation

        return json_ld_representation

    def create(self, validated_data):
        """Creates the operation; under a compost operation's URL it becomes part of that compost operation."""
        if self.context['view'].kwargs.get('compost_operation_pk'):
            validated_data['parent_activity'] = CompostOperation.objects.get(
                pk=self.context['view'].kwargs.get('compost_operation_pk'))

        return super().create(validated_data)


class CompostPileFieldSerializer(serializers.Serializer):
    """A compost pile id as a `CompostPile` reference with an `@id` URN."""
    def to_representation(self, instance):
        """Returns the pile id as an object with `@type` `CompostPile` and an `@id` URN."""
        return {
            '@id': generate_urn('CompostPile',obj_id=instance),
            '@type': 'CompostPile',
        }
    def to_internal_value(self, data):
        """Returns the value found under the empty key ('') of the incoming data."""
        return data['']


class CompostOperationSerializer(FarmCalendarActivitySerializer):
    """Serializer for compost operations: the compost pile worked on (`isOperatedOn`) and the parcel.

    The pile is a text id, shown as a `CompostPile` reference. The read-only `hasNestedOperation` and `hasMeasurement`
    list the operations and the observations that are part of the compost operation.
    """
    AllOWED_NESTED_OPERATIONS = [
        settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['irrigation']['name'],
        settings.DEFAULT_CALENDAR_ACTIVITY_TYPES['add_raw_material_operation']['name']
    ]

    hasNestedOperation = URNRelatedField(
        class_names=None, source='nested_activities', many=True,
        read_only=True
    )

    hasMeasurement = URNRelatedField(
        class_names=None, source='nested_activities', many=True,
        read_only=True
    )

    isOperatedOn = URNCharField(
        class_names=['CompostPile'], source='compost_pile_id', read_only=False, max_length=355
    )
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CompostOperation

        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'hasAgriParcel',
            'isOperatedOn',
            'hasNestedOperation', 'hasMeasurement',
            'isPartOfActivity',
        ]

    def to_representation(self, instance):
        """Splits the nested activities: operations under `hasNestedOperation`, the rest under `hasMeasurement`.

        Each reference gets its activity's class in `@type` and `@id`: AddRawMaterialOperation, IrrigationOperation or
        CompostTurningOperation; any other nested activity is shown as an Observation.
        """
        representation = super().to_representation(instance)
        representation.update({'@type': 'CompostOperation'})
        json_ld_representation = representation
        clean_nested_activities = []
        clean_nested_obs = []
        json_and_instances_list = zip(
            json_ld_representation['hasNestedOperation'],
            instance.nested_activities.all()
        )
        for json_activity, nested_activity in json_and_instances_list:
            class_name = 'Observation'
            for field in ['addrawmaterialoperation', 'irrigationoperation', 'compostturningoperation']:
                try:
                    class_name = getattr(nested_activity, field).__class__.__name__
                    break
                except ObjectDoesNotExist:
                    continue

            fixed_id = json_activity['@id'].format(class_name=class_name)
            fixed_type = json_activity['@type'].format(class_name=class_name)
            json_activity['@id'] = fixed_id
            json_activity['@type'] = fixed_type
            if class_name == 'Observation':
                clean_nested_obs.append(json_activity)
            else:
                clean_nested_activities.append(json_activity)

        json_ld_representation['hasNestedOperation'] = clean_nested_activities
        json_ld_representation['hasMeasurement'] = clean_nested_obs
        return json_ld_representation


class AnimalActivitySerializer(FarmCalendarActivitySerializer):
    """Serializer for animal activities: an activity about one animal (`hasAnimal`).

    The read-only `hasMeasurement` lists the activities that are part of it, as Observation references.
    """
    hasAnimal = URNRelatedField(
        class_names=['FarmAnimal'],
        queryset=FarmAnimal.objects.all(),
        source='animal',
        allow_null=True
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = AnimalActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'hasAnimal',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity','hasMeasurement',
        ]


    hasMeasurement = URNRelatedField(
        class_names=['Observation'], source='nested_activities', many=True,
        read_only=True
    )

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `AnimalActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'AnimalActivity'
        return representation


class AnimalLactatingActivitySerializer(AnimalActivitySerializer):
    """Serializer for lactation records of an animal: days in milk, lactation number, control and milk measurements.

    Days in milk and the lactation number must be whole numbers (the lactation number at least 1). The milk yields,
    RCS, urea, fat, protein and dry matter are each a required `QuantityValue` holding a number, which can't be
    negative, and its unit.
    """
    # Stored in number columns (10 digits, 2 decimals); both are counts, so whole numbers.
    hasDaysInMilk = amount_field(source='days_in_milk', validators=[whole_number])
    hasLactationNumber = serializers.DecimalField(
        source='lactation_number', max_digits=10, decimal_places=2, min_value=Decimal(1), validators=[whole_number])
    hasControl = serializers.CharField(source='control', max_length=255)

    hasTotalMilkYield = quantity_value_serializer_factory('total_milk_yield_unit', 'total_milk_yield_amount',
                                                          numeric=True, unit_nullable=False)(source='*', required=True)
    hasMilkYield = quantity_value_serializer_factory(
        'milk_yield_unit', 'milk_yield_amount', numeric=True, unit_nullable=False)(source='*', required=True)
    hasRCS = quantity_value_serializer_factory(
        'rcs_unit', 'rcs_amount', numeric=True, unit_nullable=False)(source='*', required=True)
    hasUrea = quantity_value_serializer_factory(
        'urea_unit', 'urea_amount', numeric=True, unit_nullable=False)(source='*', required=True)
    hasFat = quantity_value_serializer_factory(
        'fat_unit', 'fat_amount', numeric=True, unit_nullable=False)(source='*', required=True)
    hasProtein = quantity_value_serializer_factory(
        'protein_unit', 'protein_amount', numeric=True, unit_nullable=False)(source='*', required=True)
    hasDryMatter = quantity_value_serializer_factory(
        'dry_matter_unit', 'dry_matter_amount', numeric=True, unit_nullable=False)(source='*', required=True)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = AnimalLactatingActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'hasAnimal',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity','hasMeasurement',
            'hasDaysInMilk',
            'hasLactationNumber',
            'hasControl',
            'hasTotalMilkYield',
            'hasMilkYield',
            'hasRCS',
            'hasUrea',
            'hasFat',
            'hasProtein',
            'hasDryMatter'
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `AnimalLactatingActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'AnimalLactatingActivity'
        return representation


class CropPlantingActivitySerializer(FarmCalendarActivitySerializer):
    """Serializer for crop plantings: the crop (`hasAgriCrop`), what it is planted from, amount and area.

    `plantingFrom` (e.g. seed or seedling) and `hasArea` are optional; `hasAppliedAmount` is required.
    """
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )

    plantingFrom = serializers.CharField(
        source='planting_from',
        max_length=255,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    hasAppliedAmount = AppliedAmmountFieldSerializer(source='*')

    hasArea = area_field(required=False, allow_null=True)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CropPlantingActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity',
            'hasAgriCrop',
            'plantingFrom',
            'hasAppliedAmount',
            'hasArea',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CropPlantingActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'CropPlantingActivity'
        return representation


class CropHarvestActivitySerializer(FarmCalendarActivitySerializer):
    """Serializer for crop harvests: the crop (`hasAgriCrop`), amount produced (`productionAmount`) and area.

    The area is optional; the amount produced can't be negative.
    """
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )

    productionAmount = quantity_value_serializer_factory(
        'production_amount_unit', 'production_amount', numeric=True, unit_nullable=False)(source='*')

    hasArea = area_field(required=False, allow_null=True)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = CropHarvestActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity',
            'hasAgriCrop',
            'productionAmount',
            'hasArea',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `CropHarvestActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'CropHarvestActivity'
        return representation


class StartCultivationActivitySerializer(FarmCalendarActivitySerializer):
    """Serializer for the start of a cultivation: the crop (`hasAgriCrop`) and an optional `cultivationSeason`."""
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )

    cultivationSeason = serializers.CharField(
        source='cultivation_season',
        max_length=255,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = StartCultivationActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity',
            'hasAgriCrop',
            'cultivationSeason',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `StartCultivationActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'StartCultivationActivity'
        return representation


class EndCultivationActivitySerializer(FarmCalendarActivitySerializer):
    """Serializer for the end of a cultivation: the crop (`hasAgriCrop`) and an optional `cultivationSeason`."""
    hasAgriCrop = URNRelatedField(
        class_names=['FarmCrop'],
        queryset=FarmCrop.objects.all(),
        source='crop'
    )

    cultivationSeason = serializers.CharField(
        source='cultivation_season',
        max_length=255,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = EndCultivationActivity
        fields = [
            'id',
            'activityType', 'title', 'details',
            'hasStartDatetime', 'hasEndDatetime',
            'hasAgriParcel',
            'responsibleAgent', 'usesAgriculturalMachinery',
            'isPartOfActivity',
            'hasAgriCrop',
            'cultivationSeason',
        ]

    def to_representation(self, instance):
        """Returns the base JSON-LD output with `@type` set to `EndCultivationActivity`."""
        representation = super().to_representation(instance)
        representation['@type'] = 'EndCultivationActivity'
        return representation
