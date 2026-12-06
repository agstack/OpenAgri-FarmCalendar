import datetime
import uuid
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from ..schemas import generate_urn
from .base import URNRelatedField

from farm_management.models import (
    GenericFarmAsset,
    FarmCrop, FarmAnimal,
    AgriculturalMachine, FarmParcel
)


class BaseFarmAssetSerializer(serializers.ModelSerializer):
    hasAgriParcel = URNRelatedField(
        source='parcel',
        class_names=['Parcel'],
        queryset=FarmParcel.objects.all(),
    )
    dateCreated = serializers.DateTimeField(source='created_at', read_only=True)
    dateModified = serializers.DateTimeField(source='updated_at', read_only=True)
    invalidatedAtTime = serializers.DateTimeField(source='deleted_at', read_only=True)

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@id': generate_urn(instance.__class__.__name__, obj_id=representation.pop('id')),
            **representation
        }

        return json_ld_representation


class GenericFarmAssetSerializer(BaseFarmAssetSerializer):

    class Meta:
        model = GenericFarmAsset
        fields = [
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'id', 'name', 'description',
            'hasAgriParcel',
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'FarmAsset',
            **representation
        }

        return json_ld_representation



class CropSpeciesSerializerField(serializers.Serializer):
    name = serializers.CharField(source='species', max_length=255)
    variety = serializers.CharField(max_length=255)

    def to_representation(self, instance):
        variety = (getattr(instance, 'variety', '') or '')
        uuid_orig_str = "".join([
            getattr(instance, 'species', ''),
            variety,
        ])
        hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
        return {
            '@id': generate_urn('CropType', obj_id=hash_uuid),
            '@type': 'CropType',
            'name': getattr(instance, 'species', ''),
            'variety': variety,
        }


class FarmCropSerializer(BaseFarmAssetSerializer):
    cropSpecies = CropSpeciesSerializerField(source='*')

    class Meta:
        model = FarmCrop
        fields = [
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'id', 'name', 'description',
            'hasAgriParcel', 'cropSpecies',
            'growth_stage',
            'kc_init', 'kc_mid', 'kc_end'
        ]
        # Crop coefficients (FAO-56) lie between 0 and 2; each may be left empty.
        extra_kwargs = {kc: {'min_value': Decimal(0), 'max_value': Decimal(2)} for kc in ('kc_init', 'kc_mid', 'kc_end')}

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Crop',
            **representation
        }

        return json_ld_representation


class FarmAnimalGroupSerializerField(serializers.Serializer):
    # An empty name, or null for the whole group, takes the animal out of its group.
    hasName = serializers.CharField(source='animal_group', required=False, allow_blank=True, allow_null=True, max_length=255)

    def validate_empty_values(self, data):
        if data is None:
            return (True, {'animal_group': None})
        return super().validate_empty_values(data)

    def validate_hasName(self, value):
        return value or None

    def to_representation(self, instance):
        uuid_orig_str = getattr(instance, 'animal_group', '')
        if uuid_orig_str is None or uuid_orig_str is '':
            return {}
        hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
        return {
            '@id': generate_urn('AnimalGroup', obj_id=hash_uuid),
            '@type': 'AnimalGroup',
            'hasName': uuid_orig_str
        }

class FarmAnimalSerializer(BaseFarmAssetSerializer):
    # Empty or null clears the national ID.
    nationalID = serializers.CharField(source='national_id', required=False, allow_blank=True, allow_null=True)
    birthdate = serializers.DateTimeField(source='birth_date')
    isMemberOfAnimalGroup = FarmAnimalGroupSerializerField(source='*', required=False, allow_null=True)
    isCastrated = serializers.BooleanField(source='castrated', required=False)

    class Meta:
        model = FarmAnimal
        fields = [
            'id', 'nationalID', 'name', 'description',
            'hasAgriParcel',
            'sex', 'isCastrated', 'species', 'breed', 'birthdate', 'isMemberOfAnimalGroup',
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
        ]

    def validate_nationalID(self, value):
        return value or None

    def validate_birthdate(self, value):
        # A few minutes' leeway for clocks that differ; a birth date saved earlier is left as it is.
        changed = self.instance is None or value != self.instance.birth_date
        if value and changed and value > timezone.now() + datetime.timedelta(minutes=5):
            raise serializers.ValidationError("The birth date can't be in the future.")
        return value

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Animal',
            **representation
        }

        return json_ld_representation


class AgriculturalMachineSerializer(BaseFarmAssetSerializer):
    class Meta:
        model = AgriculturalMachine
        fields = [
            'id', 'name', 'description',
            'hasAgriParcel',
            'purchase_date', 'manufacturer', 'model', 'seria_number',
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'machine_type',
        ]

    def validate_purchase_date(self, value):
        # Compared with tomorrow in UTC, so "today" anywhere in the world is accepted; a date saved
        # earlier is left as it is.
        changed = self.instance is None or value != self.instance.purchase_date
        if value and changed and value > timezone.now().date() + datetime.timedelta(days=1):
            raise serializers.ValidationError("The purchase date can't be in the future.")
        return value

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'AgriculturalMachine',
            **representation
        }

        return json_ld_representation
