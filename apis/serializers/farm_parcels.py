"""API serializers for farms and parcels, with their contact person, address, boundary and location."""

import re
import uuid
from decimal import Decimal

import shapely.wkt
from shapely.errors import ShapelyError
from shapely.validation import explain_validity
from rest_framework import serializers

from farm_management.models import Farm, FarmParcel
from .base import URNRelatedField

from ..schemas import generate_urn


def snake_to_camel_lower(snake_str):
    """Turns a snake_case name into lowerCamelCase, e.g. admin_unit_l1 into adminUnitL1."""
    components = snake_str.split('_')
    return components[0] + ''.join(x.capitalize() for x in components[1:])

def optional_text(max_length=None, **kwargs):
    """A farm detail that may be left out or empty: many farms have no VAT ID, administrator or full address."""
    return serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=max_length, **kwargs)


class ContactPersonField(serializers.Serializer):
    """A farm's contact person as a nested `Person` object with `firstname` and `lastname`, both optional."""
    firstname = optional_text(255, source='contact_person_firstname')
    lastname = optional_text(255, source='contact_person_lastname')

    def to_representation(self, instance):
        """Returns the names as a `Person` with an `@id` URN derived from them; empty when neither is known."""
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
    """A farm's address as a nested `Address` object; every part is optional."""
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
        """Returns the address as an `Address` with an `@id` URN derived from all its parts."""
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
    """Serializer for farms: the name (required), the optional details, contact person and address.

    `hasAgriParcel` lists the farm's parcels (read-only). New or changed phone numbers and VAT IDs are checked for
    their format.
    """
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
        """The model the serializer is built on and the fields it shows."""
        model = Farm
        fields = [
            'status', 'deleted_at', 'created_at', 'updated_at',
            'id', 'name', 'description', 'administrator',
            'telephone', 'vatID', 'hasAgriParcel',
            'contactPerson', 'address'
        ]

    def to_representation(self, instance):
        """Replaces `id` with an `@id` URN and adds `@type` `Farm`."""
        representation = super().to_representation(instance)

        json_ld_representation = representation

        json_ld_representation['@id'] = generate_urn('Farm', obj_id=str(representation.pop('id')))
        json_ld_representation['@type'] = 'Farm'

        return json_ld_representation

    # The phone and VAT ID formats match the dashboard's farm form. They are checked only for new or
    # changed values, so a farm saved earlier with another format can still be edited; empty is allowed.
    def _is_new_or_changed(self, attr, value):
        return self.instance is None or (value or '') != (getattr(self.instance, attr) or '').strip()

    def validate_telephone(self, value):
        """Refuses a new or changed phone number in the wrong format (see telephone_problem); empty is allowed."""
        if value and self._is_new_or_changed('telephone', value):
            problem = telephone_problem(value)
            if problem:
                raise serializers.ValidationError(problem)
        return value

    def validate_vatID(self, value):
        """Refuses a new or changed VAT ID with anything but letters, digits, spaces, dots and dashes."""
        if value and self._is_new_or_changed('vat_id', value) and not VAT_ID_PATTERN.fullmatch(value):
            raise serializers.ValidationError("Use only letters, digits, spaces, dots and dashes.")
        return value


TELEPHONE_PATTERN = re.compile(r'\+?[0-9 ().-]+')
VAT_ID_PATTERN = re.compile(r'[A-Za-z0-9 .-]+')


def telephone_problem(value):
    """Digits, spaces, brackets, dashes and dots with an optional + first, and 6 to 15 digits; None when fine."""
    if not TELEPHONE_PATTERN.fullmatch(value):
        return "Use only digits, spaces, brackets, dashes or dots, with an optional + at the start."
    if not 6 <= len(re.sub(r'[^0-9]', '', value)) <= 15:
        return "Enter a phone number with 6 to 15 digits."
    return None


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
    """A parcel's boundary as a nested `Geometry` object holding WKT (`asWKT`)."""
    asWKT = serializers.CharField(source='geometry', allow_null=True)

    def to_representation(self, instance):
        """Returns the boundary as a `Geometry` whose `@id` is a URN of the parcel's `geo_id`."""
        return {
            '@id': generate_urn('Geometry', obj_id=instance.geo_id),
            '@type': 'Geometry',
            'asWKT': instance.geometry
        }

class LocationSerializerField(serializers.Serializer):
    """A parcel's location as a nested `Point` with `lat` and `long`, each checked against its range."""
    lat = serializers.DecimalField(source='latitude', max_digits=17, decimal_places=14,
                                   min_value=Decimal(-90), max_value=Decimal(90))
    long = serializers.DecimalField(source='longitude', max_digits=17, decimal_places=14,
                                    min_value=Decimal(-180), max_value=Decimal(180))

    def to_representation(self, instance):
        """Returns the location as a `Point` whose `@id` is the parcel's `geo_id` as stored (not a URN)."""
        return {
            '@id': instance.geo_id,
            '@type': 'Point',
            'lat': instance.latitude,
            'long': instance.longitude,
        }


class FarmParcelSerializer(serializers.ModelSerializer):
    """Serializer for parcels: identifier, area, validity period, category, yes/no flags, boundary and location.

    `farm` refers to the parcel's farm and the read-only `hasAgriCrop` lists its crops.
    """
    # The validity period, region and toponym are optional, as in the model and Farm Calendar's own form.
    validFrom = serializers.DateTimeField(source='valid_from', required=False, allow_null=True)
    validTo = serializers.DateTimeField(source='valid_to', required=False, allow_null=True)
    category = serializers.CharField(source='parcel_type', max_length=50)
    hasAgriCrop = URNRelatedField(class_names=['Crop'], source='farmcrops', many=True, read_only=True)

    hasIrrigationFlow = serializers.DecimalField(
        max_digits=15, decimal_places=2, source='irrigation_flow', allow_null=True, min_value=Decimal(0)
    )
    category = serializers.CharField(source='parcel_type', max_length=50)
    inRegion = serializers.CharField(source='in_region', required=False, allow_null=True, allow_blank=True,
                                     max_length=255)
    hasToponym = serializers.CharField(source='has_toponym', required=False, allow_null=True, allow_blank=True,
                                       max_length=255)
    isNitroArea = serializers.BooleanField(source='is_nitro_area')
    isNatura2000Area = serializers.BooleanField(source='is_natura2000_area')
    isPdopgArea = serializers.BooleanField(source='is_pdopg_area')
    isIrrigated = serializers.BooleanField(source='is_irrigated')
    isCultivatedInLevels = serializers.BooleanField(source='is_cultivated_in_levels')
    isGroundSlope = serializers.BooleanField(source='is_ground_slope')
    hasGeometry = GeometrySerializerField(source='*', allow_null=True)
    location = LocationSerializerField(source='*')

    farm = URNRelatedField(class_names=['Farm'], queryset=Farm.active_objects.all())

    class Meta:
        """The model the serializer is built on and the fields it shows."""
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
        extra_kwargs = {'area': {'min_value': Decimal(0)}}

    def validate(self, attrs):
        """Checks that a new or changed boundary is a valid polygon and that `validTo` isn't before `validFrom`.

        Values saved earlier are left as they are, so older parcels can still be edited.
        """
        # A new or changed boundary must be a valid polygon; one saved earlier is left as it is,
        # so older parcels can still be edited.
        geometry = attrs.get('geometry')
        if geometry and (self.instance is None or geometry != self.instance.geometry):
            problem = boundary_problem(geometry)
            if problem:
                raise serializers.ValidationError({'hasGeometry': {'asWKT': [problem]}})

        # The period can't end before it starts. When only one date is sent (PATCH), the other is the
        # stored one; a period saved earlier is only checked once either date changes.
        dates = {}
        changed = False
        for name in ('valid_from', 'valid_to'):
            stored = getattr(self.instance, name, None)
            dates[name] = attrs.get(name, stored)
            changed = changed or (name in attrs and attrs[name] != stored)
        if changed and dates['valid_from'] and dates['valid_to'] and dates['valid_to'] < dates['valid_from']:
            raise serializers.ValidationError({'validTo': ["Valid to must be on or after valid from."]})
        return attrs

    def to_representation(self, instance):
        """Adds `@type` `Parcel` and an `@id` URN (`urn:farmcalendar:FarmParcel:<id>`) in place of `id`."""
        representation = super().to_representation(instance)

        json_ld_representation = {
            '@type': 'Parcel',
            '@id': generate_urn('FarmParcel', obj_id=str(representation.pop('id'))),
            **representation
        }

        return json_ld_representation
