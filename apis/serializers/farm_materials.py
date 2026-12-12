"""API serializers for the fertiliser and pesticide catalogues."""

import re
from decimal import Decimal
from rest_framework import serializers

from farm_management.models import (
    Fertilizer,
    Pesticide
)


from ..schemas import generate_urn



class BaseTreatmentMaterialsSerializer(serializers.ModelSerializer):
    """Base of the fertiliser and pesticide serializers: name, active substance, cost, target and dates.

    Text lengths follow the model columns, the cost can't be negative and the dates are read-only.
    """
    # Limits follow the model columns, so overlong text is refused instead of failing in the database.
    hasCommercialName = serializers.CharField(source='name', max_length=100)
    hasActiveSubstance = serializers.CharField(source='active_substance', max_length=255)
    hasCost = serializers.DecimalField(
        max_digits=10, decimal_places=2, source='cost', min_value=Decimal(0),
    )
    isPricePer = serializers.CharField(source='price_unit', max_length=255)
    isTargetedTowards = serializers.CharField(source='targeted_towards', max_length=255)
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


# N-P-K as on the bag, e.g. "15-2-15", optionally followed by other nutrients such as "+ 10 SO3",
# "+ 2MgO" or "+ 10%" (decimals with a point or a comma). The dashboard's fertiliser form uses the same rule.
_NUMBER = r'[0-9]+(?:[.,][0-9]+)?'
NPK_PATTERN = re.compile(
    rf'{_NUMBER}\s*-\s*{_NUMBER}\s*-\s*{_NUMBER}'
    rf'(?:\s*\+\s*{_NUMBER}\s*%?\s*(?:[A-Za-z][A-Za-z0-9]*)?)*'
)
NPK_PROBLEM = "Use the N-P-K form, e.g. 15-2-15, optionally followed by other nutrients such as + 10 SO3."


class FertilizerSerializer(BaseTreatmentMaterialsSerializer):
    """Serializer for fertilisers: the common fields and the nutrient concentration in N-P-K form."""
    # May be left out or empty (not every fertiliser label gives an N-P-K ratio).
    hasNutrientConcentration = serializers.CharField(source='nutrient_concentration', max_length=64,
                                                     required=False, allow_blank=True)

    def validate_hasNutrientConcentration(self, value):
        """Refuses a new or changed concentration not in N-P-K form, e.g. 15-2-15 or 15-2-15 + 10 SO3; empty is fine."""
        # Checked on create and when changed, so a fertiliser saved earlier in another form
        # (older versions stored a single number, e.g. "20.00") can still be edited.
        if (value and (self.instance is None or value != self.instance.nutrient_concentration)
                and not NPK_PATTERN.fullmatch(value)):
            raise serializers.ValidationError(NPK_PROBLEM)
        return value

    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = Fertilizer
        fields = [
            'id',
            'hasCommercialName', 'description',
            'hasCost', 'isPricePer', 'hasActiveSubstance', 'isTargetedTowards',
            'hasNutrientConcentration',
            'status',
            'dateCreated', 'dateModified', 'invalidatedAtTime',
        ]

    def to_representation(self, instance):
        """Adds `@type` `Fertilizer` to the base output."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'Fertilizer'})
        json_ld_representation = representation

        return json_ld_representation


class PesticideSerializer(BaseTreatmentMaterialsSerializer):
    """Serializer for pesticides: the common fields and the pre-harvest interval in days."""
    # Days; the column is a 32-bit integer.
    hasPreharvestInterval = serializers.IntegerField(source='preharvest_interval', min_value=0, max_value=2147483647)
    class Meta:
        """The model the serializer is built on and the fields it shows."""
        model = Pesticide
        fields = [
            'id',
            'hasCommercialName', 'description',
            'hasCost', 'isPricePer', 'hasActiveSubstance', 'isTargetedTowards',
            'hasPreharvestInterval',
            'status',
            'dateCreated', 'dateModified', 'invalidatedAtTime',
        ]

    def to_representation(self, instance):
        """Adds `@type` `Pesticide` to the base output."""
        representation = super().to_representation(instance)
        representation.update({'@type': 'Pesticide'})
        json_ld_representation = representation

        return json_ld_representation
