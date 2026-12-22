"""Base models of the farm calendar: activity types, activities, observations and alerts."""

import uuid
import datetime
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.validators import RegexValidator



class FarmCalendarActivityType(models.Model):
    """This refers to a generic types of activity that is displayed on the farm calendar.

    It is used to represent both observation types and operation types, with a descrition of what is this type of
    activity, and the colors that should be used to represent this in the calendar. The list of default farm activity
    types is set on settings.DEFAULT_CALENDAR_ACTIVITY_TYPES. These default types are main activity types (observations
    and operations) already identified during development. However, the user may add their own generic activity type
    that is not covered by the defaults.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, db_index=True, editable=False, unique=True,
                          blank=False, null=False, verbose_name='ID')
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    # Fields for color codes
    background_color = models.CharField(
        max_length=7,
        validators=[RegexValidator(regex='^#[0-9A-Fa-f]{6}$', message='Enter a valid hex color code.')],
        default='#007bff',  # Default color
    )
    border_color = models.CharField(
        max_length=7,
        validators=[RegexValidator(regex='^#[0-9A-Fa-f]{6}$', message='Enter a valid hex color code.')],
        default='#007bff',  # Default color
    )
    text_color = models.CharField(
        max_length=7,
        validators=[RegexValidator(regex='^#[0-9A-Fa-f]{6}$', message='Enter a valid hex color code.')],
        default='#000000',  # Default text color
    )

    class ActivityCategoryChoices(models.TextChoices):
        """Categories of activity type: activity, observation or alert.

        For a type without a form of its own, the category decides which generic form the web pages use.
        """
        ACTIVITY = 'activity', _('Activity')
        OBSERVATION = 'observation', _('Observation')
        ALERT = 'alert', _('Alert')

    category = models.CharField(max_length=50, choices=ActivityCategoryChoices.choices,
                                        default=ActivityCategoryChoices.ACTIVITY)


    def __str__(self):
        """Returns the type's name."""
        return self.name


class FarmCalendarActivity(models.Model):
    """An occurrence of some farm activity on the calendar.

    This will be the base for both the operations and observations, as in how they are presented in a calendar and what
    type of activity (or event) this is about.
    """
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Farm Activity"
        verbose_name_plural = "Farm Activities"

    ACTIVITY_NAME = None

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, db_index=True, editable=False, unique=True,
                          blank=False, null=False, verbose_name='ID')

    # PROTECT: a type, parcel or crop that records still use cannot be deleted (the API answers 409); one
    # DELETE used to take every record under it with it, for every farm.
    activity_type = models.ForeignKey(FarmCalendarActivityType, on_delete=models.PROTECT)
    title = models.CharField(max_length=200, blank=True)
    start_datetime = models.DateTimeField(default=datetime.date.today)
    end_datetime = models.DateTimeField(blank=True, null=True)

    details = models.TextField(blank=True, null=True)

    responsible_agent = models.CharField(blank=True, null=True)
    # need to change this into a operation model instead...
    agricultural_machinery = models.ManyToManyField('farm_management.AgriculturalMachine',
                                                    related_name='used_in_operations', blank=True)

    parcel = models.ForeignKey(
        'farm_management.FarmParcel',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_('Has Parcel')
    )


    parent_activity = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        related_name="nested_activities",  # This will act as the reverse relation
        null=True,
        blank=True
    )

    def __str__(self):
        """Returns the title and the start date and time, e.g. "Irrigation (2026-05-01 08:00)"."""
        return f"{self.title} ({self.start_datetime.strftime('%Y-%m-%d %H:%M')})"

    @classmethod
    def built_in_activity_type(cls):
        """The type of a built-in activity (one with ACTIVITY_NAME).

        It is found by the fixed ID it has on every installation (settings.DEFAULT_CALENDAR_ACTIVITY_TYPES, made by the
        initial_setup command), not by its name, so that someone can rename it without the next activity making a second
        type with the old name.
        """
        defaults = next((values for values in settings.DEFAULT_CALENDAR_ACTIVITY_TYPES.values()
                         if values['name'] == cls.ACTIVITY_NAME), None)
        if defaults is None:
            return FarmCalendarActivityType.objects.get_or_create(name=cls.ACTIVITY_NAME)[0]

        activity_type = FarmCalendarActivityType.objects.filter(pk=defaults['id']).first()
        if activity_type is None:
            # Not set up yet (e.g. a new database before initial_setup): a type that already has
            # the name, or else the built-in type with its fixed ID.
            activity_type = FarmCalendarActivityType.objects.filter(name=defaults['name']).first()
        if activity_type is None:
            fields = ('name', 'description', 'category', 'background_color', 'border_color', 'text_color')
            activity_type = FarmCalendarActivityType.objects.create(
                id=defaults['id'], **{field: defaults[field] for field in fields if field in defaults})
        return activity_type

    def save(self, *args, **kwargs):
        """Fills in a missing activity type and title, then saves.

        A built-in activity (one with ACTIVITY_NAME) gets its built-in type when none is set; an empty title
        becomes the name of the activity type.
        """
        # activity_type_id, as reading activity_type before one is set raises an error instead of giving None.
        if self.activity_type_id is None and self.ACTIVITY_NAME is not None:
            self.activity_type = self.built_in_activity_type()

        if self.title is None or self.title == '':
            self.title = self.activity_type.name

        super().save(*args, **kwargs)


class Observation(FarmCalendarActivity):
    """An observation on the calendar: the observed property, its value and unit, and optionally the sensor.

    Base of the built-in observations; observation types without a model of their own are stored as this.
    """
    sensor_id = models.CharField(_('Made By Sensor'), max_length=255, blank=True, null=True)

    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Observation"
        verbose_name_plural = "Observations"

    value = models.CharField(max_length=255)
    value_unit = models.CharField(max_length=255, blank=True, null=True)
    observed_property = models.CharField(max_length=255)


class Alert(FarmCalendarActivity):
    """An alert on the calendar, with a severity from minor to critical.

    Its parent_activity can point to the observation it relates to ("Related Observation" in the form).
    """
    class Meta:
        """The names Django shows for this model, in the admin and in messages."""
        verbose_name = "Alert"
        verbose_name_plural = "Alerts"


    class AlertSeverityChoices(models.TextChoices):
        """Severity levels of an alert: minor, moderate, severe, major or critical."""
        MINOR = 'minor', _('Minor')
        MODERATE = 'moderate', _('Moderate')
        SEVERE = 'severe', _('Severe')
        MAJOR = 'major', _('Major')
        CRITICAL = 'critical', _('Critical')


    severity = models.CharField(_('Severity'), max_length=255, choices=AlertSeverityChoices.choices,
                                default=AlertSeverityChoices.MODERATE)


class BaseParcelAreaObservation(Observation):
    """Abstract base for observations that cover an area; adds the area field."""
    area = models.DecimalField(_('Has Area'), max_digits=15, decimal_places=2, default=0.0)

    class Meta:
        """Abstract, with the names Django shows for the observations built on it."""
        abstract = True
        verbose_name = "Base Parcel Area Observation"
        verbose_name_plural = "Base Parcel Area Observations"
