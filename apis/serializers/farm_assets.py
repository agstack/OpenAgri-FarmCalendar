"""API serializers for farm assets: generic assets, crops, animals and agricultural machines."""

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
    """Base of the asset serializers: the parcel (`hasAgriParcel`) and three read-only times.

    They are `dateCreated`, `dateModified` and `invalidatedAtTime` (when it was deleted).
    """
    hasAgriParcel = URNRelatedField(
        source='parcel',
        class_names=['Parcel'],
        queryset=FarmParcel.active_objects.all(),
    )
    dateCreated = serializers.DateTimeField(source='created_at', read_only=True)
    dateModified = serializers.DateTimeField(source='updated_at', read_only=True)
    invalidatedAtTime = serializers.DateTimeField(source='deleted_at', read_only=True)

    def to_representation(self, instance):
        """Replaces `id` with an `@id` URN named after the model class."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@id': generate_urn(instance.__class__.__name__, obj_id=representation.pop('id')),
            **representation
        }

        return json_ld_representation


class GenericFarmAssetSerializer(BaseFarmAssetSerializer):
    """Serializer for generic farm assets: name, description, status and parcel."""
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = GenericFarmAsset
        fields = [
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'id', 'name', 'description',
            'hasAgriParcel',
        ]

    def to_representation(self, instance):
        """Adds `@type` `FarmAsset` to the base output (the `@id` URN keeps the model name, GenericFarmAsset)."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'FarmAsset',
            **representation
        }

        return json_ld_representation



class CropSpeciesSerializerField(serializers.Serializer):
    """A crop's species and variety as a nested `CropType` object (`name`, `variety`)."""
    name = serializers.CharField(source='species', max_length=255)
    variety = serializers.CharField(max_length=255)

    def to_representation(self, instance):
        """Returns the species and variety as a `CropType` with an `@id` URN derived from both."""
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
    """Serializer for crops: species and variety (`cropSpecies`), growth stage and crop coefficients.

    The FAO-56 crop coefficients `kc_init`, `kc_mid` and `kc_end` lie between 0 and 2; each may be left empty.
    """
    cropSpecies = CropSpeciesSerializerField(source='*')

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = FarmCrop
        fields = [
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'id', 'name', 'description',
            'hasAgriParcel', 'cropSpecies',
            'growth_stage',
            'kc_init', 'kc_mid', 'kc_end'
        ]
        # Crop coefficients (FAO-56) lie between 0 and 2; each may be left empty.
        extra_kwargs = {kc: {'min_value': Decimal(0), 'max_value': Decimal(2)}
                        for kc in ('kc_init', 'kc_mid', 'kc_end')}

    def to_representation(self, instance):
        """Adds `@type` `Crop` to the base output (the `@id` URN keeps the model name, FarmCrop)."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Crop',
            **representation
        }

        return json_ld_representation


class FarmAnimalGroupSerializerField(serializers.Serializer):
    """An animal's group as a nested `AnimalGroup` object with the group's name (`hasName`)."""
    # An empty name, or null for the whole group, takes the animal out of its group.
    hasName = serializers.CharField(source='animal_group', required=False, allow_blank=True, allow_null=True,
                                    max_length=255)

    def validate_empty_values(self, data):
        """Accepts null for the whole object as no group, instead of refusing it."""
        if data is None:
            return (True, {'animal_group': None})
        return super().validate_empty_values(data)

    def validate_hasName(self, value):
        """Stores an empty group name as None (no group)."""
        return value or None

    def to_representation(self, instance):
        """Returns the group as an `AnimalGroup` with an `@id` URN derived from its name; empty without a group."""
        uuid_orig_str = getattr(instance, 'animal_group', '')
        if uuid_orig_str is None or uuid_orig_str == '':
            return {}
        hash_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uuid_orig_str))
        return {
            '@id': generate_urn('AnimalGroup', obj_id=hash_uuid),
            '@type': 'AnimalGroup',
            'hasName': uuid_orig_str
        }

class FarmAnimalSerializer(BaseFarmAssetSerializer):
    """Serializer for animals: national ID, sex, castration, species, breed, birth date, group, and when the animal
    came to and left the farm and from whom."""
    # Empty or null clears the national ID.
    nationalID = serializers.CharField(source='national_id', required=False, allow_blank=True, allow_null=True)
    birthdate = serializers.DateTimeField(source='birth_date')
    isMemberOfAnimalGroup = FarmAnimalGroupSerializerField(source='*', required=False, allow_null=True)
    isCastrated = serializers.BooleanField(source='castrated', required=False)
    # When the animal came to and left the farm, and the farm or person it came from; all optional, null clears them.
    entryDate = serializers.DateField(source='entry_date', required=False, allow_null=True)
    leavingDate = serializers.DateField(source='leaving_date', required=False, allow_null=True)
    previousOwner = serializers.CharField(source='previous_owner', required=False, allow_blank=True,
                                          allow_null=True, max_length=255)

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = FarmAnimal
        fields = [
            'id', 'nationalID', 'name', 'description',
            'hasAgriParcel',
            'sex', 'isCastrated', 'species', 'breed', 'birthdate', 'isMemberOfAnimalGroup',
            'entryDate', 'leavingDate', 'previousOwner',
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
        ]

    def validate_nationalID(self, value):
        """Stores an empty national ID as None."""
        return value or None

    def validate_previousOwner(self, value):
        """Stores an empty previous owner as None."""
        return value or None

    def validate(self, attrs):
        """Refuses a leaving date before the entry date (either may come from the stored animal on a change)."""
        attrs = super().validate(attrs)
        entry = attrs.get('entry_date', getattr(self.instance, 'entry_date', None))
        leaving = attrs.get('leaving_date', getattr(self.instance, 'leaving_date', None))
        if entry and leaving and leaving < entry:
            raise serializers.ValidationError({'leavingDate': "The leaving date can't be before the entry date."})
        return attrs

    def validate_birthdate(self, value):
        """Refuses a new or changed birth date in the future; up to five minutes ahead is allowed."""
        # A few minutes' leeway for clocks that differ; a birth date saved earlier is left as it is.
        changed = self.instance is None or value != self.instance.birth_date
        if value and changed and value > timezone.now() + datetime.timedelta(minutes=5):
            raise serializers.ValidationError("The birth date can't be in the future.")
        return value

    def to_representation(self, instance):
        """Adds `@type` `Animal` to the base output (the `@id` URN keeps the model name, FarmAnimal)."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Animal',
            **representation
        }

        return json_ld_representation


class AgriculturalMachineSerializer(BaseFarmAssetSerializer):
    """Serializer for agricultural machines: purchase date, manufacturer, model, serial number and type."""
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = AgriculturalMachine
        fields = [
            'id', 'name', 'description',
            'hasAgriParcel',
            'purchase_date', 'manufacturer', 'model', 'seria_number',
            'status', 'invalidatedAtTime', 'dateCreated', 'dateModified',
            'machine_type',
        ]

    def validate_purchase_date(self, value):
        """Refuses a new or changed purchase date after tomorrow (UTC), so that today anywhere is accepted."""
        # Compared with tomorrow in UTC, so "today" anywhere in the world is accepted; a date saved
        # earlier is left as it is.
        changed = self.instance is None or value != self.instance.purchase_date
        if value and changed and value > timezone.now().date() + datetime.timedelta(days=1):
            raise serializers.ValidationError("The purchase date can't be in the future.")
        return value

    def to_representation(self, instance):
        """Adds `@type` `AgriculturalMachine` to the base output."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'AgriculturalMachine',
            **representation
        }

        return json_ld_representation
