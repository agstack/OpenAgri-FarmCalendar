import uuid

import shapely.wkt
from shapely.errors import ShapelyError
from shapely.validation import explain_validity
from rest_framework import serializers

from farm_management.models import Farm, FarmParcel
from .base import JSONLDSerializer, URNRelatedField

from ..schemas import URN_BASE_NAMESPACE, generate_urn


def snake_to_camel_lower(snake_str):
    components = snake_str.split('_')
    return components[0] + ''.join(x.capitalize() for x in components[1:])

def optional_text(max_length=None, **kwargs):
    """A farm detail that may be left out or empty: many farms have no VAT ID, administrator or full address."""
    return serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=max_length, **kwargs)


class ContactPersonField(serializers.Serializer):
    firstname = optional_text(255, source='contact_person_firstname')
    lastname = optional_text(255, source='contact_person_lastname')

    def to_representation(self, instance):
        # Shown when either name is known; the @id is derived from the names, as before.
        firstname = instance.contact_person_firstname or ''
        lastname = instance.contact_person_lastname or ''
        if not (firstname or lastname):
            return {}
        contact_person_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, firstname + lastname))
        return {
            'firstname': firstname,
            'lastname': lastname,
            '@id': generate_urn('ContactPerson', obj_id=contact_person_id),
            '@type': 'Person'
        }


class AddressField(serializers.Serializer):
    adminUnitL1 = optional_text(255, source='admin_unit_l1')
    adminUnitL2 = optional_text(255, source='admin_unit_l2')
    addressArea = optional_text(255, source='address_area')
    municipality = optional_text(255)
    community = optional_text(255)
    locatorName = optional_text(255, source='locator_name')

    def _get_none_attr_as_empty_str(self, instance, attr):
        val = getattr(instance, attr)
        if val is None:
            return ''
        return val

    def to_representation(self, instance):
        address_str = "".join([
            self._get_none_attr_as_empty_str(instance, 'admin_unit_l1'),
            self._get_none_attr_as_empty_str(instance, 'admin_unit_l2'),
            self._get_none_attr_as_empty_str(instance, 'address_area'),
            self._get_none_attr_as_empty_str(instance, 'municipality'),
            self._get_none_attr_as_empty_str(instance, 'community'),
            self._get_none_attr_as_empty_str(instance, 'locator_name'),
        ])
        address_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, address_str))
        return {
            '@id': generate_urn('Address', obj_id=address_id),
            '@type': 'Address',
            'adminUnitL1': getattr(instance, 'admin_unit_l1'),
            'adminUnitL2': getattr(instance, 'admin_unit_l2'),
            'addressArea': getattr(instance, 'address_area'),
            'municipality': getattr(instance, 'municipality'),
            'community': getattr(instance, 'community'),
            'locatorName': getattr(instance, 'locator_name')
        }

class FarmSerializer(serializers.ModelSerializer):
    # Only the name is required; the other details are optional (limits follow the Farm model).
    contactPerson = ContactPersonField(source='*', required=False)
    address = AddressField(source='*', required=False)

    name = serializers.CharField(max_length=255)
    description = optional_text()
    administrator = optional_text(255)
    telephone = optional_text(20)
    vatID = optional_text(50, source='vat_id')
    hasAgriParcel = URNRelatedField(source='farm_parcels', class_names=["Parcel"], many=True, read_only=True)


    class Meta:
        model = Farm
        fields = [
            'status', 'deleted_at', 'created_at', 'updated_at',
            'id', 'name', 'description', 'administrator',
            'telephone', 'vatID', 'hasAgriParcel',
            'contactPerson', 'address'
        ]

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = representation

        json_ld_representation['@id'] = generate_urn('Farm', obj_id=str(representation.pop('id')))
        json_ld_representation['@type'] = 'Farm'

        return json_ld_representation

def boundary_problem(wkt):
    """Why a parcel boundary in WKT can't be used (longitude first), or None when it's fine."""
    try:
        shape = shapely.wkt.loads(wkt)
    except (ShapelyError, ValueError, TypeError):
        return "This isn't valid WKT."
    if shape.is_empty or shape.geom_type not in ('Polygon', 'MultiPolygon'):
        return "The boundary must be a polygon."
    min_long, min_lat, max_long, max_lat = shape.bounds
    if min_long < -180 or max_long > 180 or min_lat < -90 or max_lat > 90:
        return "Longitude must be between -180 and 180 and latitude between -90 and 90 (WKT lists longitude first)."
    if not shape.is_valid:
        return f"The boundary isn't a valid shape: {explain_validity(shape)}."
    return None


class GeometrySerializerField(serializers.Serializer):
    asWKT = serializers.CharField(source='geometry', allow_null=True)

    def to_representation(self, instance):

        return {
            '@id': generate_urn('Geometry', obj_id=instance.geo_id),
            '@type': 'Geometry',
            'asWKT': instance.geometry
        }

class LocationSerializerField(serializers.Serializer):
    lat = serializers.DecimalField(source='latitude', max_digits=17, decimal_places=14)
    long = serializers.DecimalField(source='longitude', max_digits=17, decimal_places=14)

    def to_representation(self, instance):
        return {
            '@id': instance.geo_id,
            '@type': 'Point',
            'lat': instance.latitude,
            'long': instance.longitude,
        }


class FarmParcelSerializer(serializers.ModelSerializer):
    validFrom = serializers.DateTimeField(source='valid_from')
    validTo = serializers.DateTimeField(source='valid_to')
    category = serializers.CharField(source='parcel_type', max_length=50)
    hasAgriCrop = URNRelatedField(class_names=['Crop'], source='farmcrops', many=True, read_only=True)

    hasIrrigationFlow = serializers.DecimalField(
        max_digits=15, decimal_places=2, source='irrigation_flow', allow_null=True
    )
    category = serializers.CharField(source='parcel_type', max_length=50)
    inRegion = serializers.CharField(source='in_region', allow_null=True, max_length=255)
    hasToponym = serializers.CharField(source='has_toponym', allow_null=True, max_length=255)
    isNitroArea = serializers.BooleanField(source='is_nitro_area')
    isNatura2000Area = serializers.BooleanField(source='is_natura2000_area')
    isPdopgArea = serializers.BooleanField(source='is_pdopg_area')
    isIrrigated = serializers.BooleanField(source='is_irrigated')
    isCultivatedInLevels = serializers.BooleanField(source='is_cultivated_in_levels')
    isGroundSlope = serializers.BooleanField(source='is_ground_slope')
    hasGeometry = GeometrySerializerField(source='*', allow_null=True)
    location = LocationSerializerField(source='*')

    farm = URNRelatedField(class_names=['Farm'], queryset=Farm.objects.all())

    class Meta:
        model = FarmParcel

        fields = [
            'status', 'deleted_at', 'created_at', 'updated_at',
            'id', 'identifier', 'description', 'validFrom', 'validTo', 'area',
            'hasIrrigationFlow', 'category', 'inRegion', 'hasToponym',
            'isNitroArea', 'isNatura2000Area', 'isPdopgArea', 'isIrrigated',
            'isCultivatedInLevels', 'isGroundSlope', 'depiction',
            'hasGeometry', 'location',
            'hasAgriCrop',
            'farm'
        ]

    def validate(self, attrs):
        # A new or changed boundary must be a valid polygon; one saved earlier is left as it is,
        # so older parcels can still be edited.
        geometry = attrs.get('geometry')
        if geometry and (self.instance is None or geometry != self.instance.geometry):
            problem = boundary_problem(geometry)
            if problem:
                raise serializers.ValidationError({'hasGeometry': {'asWKT': [problem]}})
        return attrs

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Parcel',
            '@id': generate_urn('FarmParcel', obj_id=str(representation.pop('id'))),
            **representation
        }

        return json_ld_representation
