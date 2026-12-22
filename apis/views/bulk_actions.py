"""Bulk API endpoint that creates animals and their lactation records in one request."""

# views/bulk_actions.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status
from django.db import transaction
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework import serializers

from farm_management.models import FarmAnimal
from ..serializers import FarmAnimalSerializer, AnimalLactatingActivitySerializer



def _bulk_shape_problem(data):
    """What is wrong with the shape of a bulk body, or None: a list of items, each with an `animal` object and
    an `activities` list."""
    if not isinstance(data, list):
        return 'Send a list of items, each with an "animal" object and an "activities" list.'
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or not isinstance(item.get('animal'), dict) \
                or not isinstance(item.get('activities'), list):
            return f'Item {n} must be an object with an "animal" object and an "activities" list.'
    return None


class BulkAnimalActivityItemSerializer(serializers.Serializer):
    """One item of the bulk request and response: an animal and its lactating activities."""
    animal = FarmAnimalSerializer()
    activities = AnimalLactatingActivitySerializer(many=True)


class BulkAnimalLactatingActivitiesView(APIView):
    """Endpoint `bulk/animal-lactating-activities/`: creates animals and their lactation records in one go."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=BulkAnimalActivityItemSerializer(many=True),
        responses={
            201: OpenApiResponse(
                response=BulkAnimalActivityItemSerializer(many=True),
                description="Successfully created animals and activities"
            ),
            400: OpenApiResponse(
                description="Bad request - validation error"
            ),
        },
        description="""
        Create multiple animals and their lactating activities in a single request.

        Each item in the list should contain:
        - `animal`: Animal data (same as FarmAnimals endpoint)
        - `activities`: List of lactating activities (same as AnimalLactatingActivities endpoint)

        The entire operation is atomic - if any animal or activity fails validation,
        nothing will be saved.
        """,
        tags=['bulk']
    )
    @transaction.atomic
    def post(self, request, version=None):  # noqa: ARG002 - DRF passes the URL's version by name
        """Creates the animals and their lactating activities in one transaction; an invalid item saves nothing.

        The first stored animal with the item's `nationalID` is used instead of creating a new one; an item without a
        `nationalID` always gets a new animal. Sign-in is required. An activity with
        the same animal, activity type, start time and title as a stored one is skipped and left out of the response.
        Responds 201 with each animal and the activities created.
        """
        results = []

        shape_problem = _bulk_shape_problem(request.data)
        if shape_problem:
            return Response({'detail': shape_problem}, status=status.HTTP_400_BAD_REQUEST)

        for item in request.data:
            # Create the animal first
            national_id = item['animal'].get('nationalID')
            created_activities = []

            # Without a national ID, looking one up would find any animal that has none.
            animal = FarmAnimal.objects.filter(national_id=national_id).first() if national_id else None

            if animal:
                # Use existing animal
                animal_serializer = FarmAnimalSerializer(animal)
            else:
                # Create new animal
                animal_serializer = FarmAnimalSerializer(data=item['animal'])
                animal_serializer.is_valid(raise_exception=True)
                animal = animal_serializer.save()

            # Create lactating activities referencing this animal
            for activity_data in item['activities']:
                activity_data['hasAnimal'] = f"urn:farmcalendar:FarmAnimal:{animal.id}"
                # Add empty list for agricultural machinery
                activity_data['usesAgriculturalMachinery'] = []
                activity_serializer = AnimalLactatingActivitySerializer(data=activity_data)
                activity_serializer.is_valid(raise_exception=True)


                validated_data = activity_serializer.validated_data

                duplicate_exists = activity_serializer.Meta.model.objects.filter(
                    animal_id=animal.id,
                    activity_type=validated_data.get('activity_type'),
                    start_datetime=validated_data.get('start_datetime'),
                    title=validated_data.get('title')
                ).exists()

                if not duplicate_exists:
                    activity_serializer.save()
                    created_activities.append(activity_serializer.data)

            results.append({
                'animal': animal_serializer.data,
                'activities': created_activities
            })

        return Response(results, status=status.HTTP_201_CREATED)
