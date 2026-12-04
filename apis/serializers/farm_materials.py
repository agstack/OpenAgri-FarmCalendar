import uuid
from rest_framework import serializers

from farm_management.models import (
    Fertilizer,
    Pesticide
)


from ..schemas import generate_urn



class BaseTreatmentMaterialsSerializer(serializers.ModelSerializer):
    # hasCost = serializers.CharField(source='in_region', allow_null=True)

    # Limits follow the model columns, so overlong text is refused instead of failing in the database.
    hasCommercialName = serializers.CharField(source='name', max_length=100)
    hasActiveSubstance = serializers.CharField(source='active_substance', max_length=255)
    hasCost = serializers.DecimalField(
        max_digits=10, decimal_places=2, source='cost',
    )
    isPricePer = serializers.CharField(source='price_unit', max_length=255)
    isTargetedTowards = serializers.CharField(source='targeted_towards', max_length=255)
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


class FertilizerSerializer(BaseTreatmentMaterialsSerializer):
    hasNutrientConcentration = serializers.CharField(source='nutrient_concentration', max_length=64)

    class Meta:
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
        representation = super().to_representation(instance)
        representation.update({'@type': 'Fertilizer'})
        json_ld_representation = representation

        return json_ld_representation


class PesticideSerializer(BaseTreatmentMaterialsSerializer):
    # Days; the column is a 32-bit integer.
    hasPreharvestInterval = serializers.IntegerField(source='preharvest_interval', min_value=0, max_value=2147483647)
    class Meta:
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
        representation = super().to_representation(instance)
        representation.update({'@type': 'Pesticide'})
        json_ld_representation = representation

        return json_ld_representation
