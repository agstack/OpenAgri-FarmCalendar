import csv
import gzip
import os

from django.core.management.base import BaseCommand

from farm_management.models import Fertilizer, Pesticide

# The fertiliser and pesticide catalogue (the Italian national registers, as used by the OpenAgri pilots):
# "registry entries", recognisable by the placeholder cost unit and target, as opposed to products a user adds.
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data')
REGISTRY = {'price_unit': 'n/d', 'targeted_towards': 'n/d'}
CATALOGUE = [
    (Fertilizer, 'fertilizers.csv.gz', 'nutrient_concentration', str),
    (Pesticide, 'pesticides.csv.gz', 'preharvest_interval', int),
]
BATCH = 2000


class Command(BaseCommand):
    help = "Load the fertiliser and pesticide catalogue into empty tables (nothing happens when registry entries exist)."

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Load even when registry entries exist (existing ids are kept).')

    def handle(self, *_args, **options):
        for model, file_name, extra_field, cast in CATALOGUE:
            label = model._meta.verbose_name_plural
            existing = model.objects.filter(**REGISTRY).count()
            if existing and not options['force']:
                self.stdout.write(f'{label}: {existing} registry entries already there; skipped.')
                continue
            path = os.path.join(DATA_DIR, file_name)
            if not os.path.exists(path):
                self.stdout.write(self.style.WARNING(f'{label}: {path} is missing; nothing loaded.'))
                continue
            created = 0
            with gzip.open(path, 'rt', encoding='utf-8', newline='') as f:
                rows = []
                for row in csv.DictReader(f):
                    rows.append(model(
                        id=row['id'], name=row['name'], description=row['description'] or None,
                        active_substance=row['active_substance'], cost=0, **REGISTRY,
                        **{extra_field: cast(row[extra_field] or 0) if cast is int else row[extra_field]},
                    ))
                    if len(rows) >= BATCH:
                        created += len(model.objects.bulk_create(rows, ignore_conflicts=True))
                        rows = []
                if rows:
                    created += len(model.objects.bulk_create(rows, ignore_conflicts=True))
            self.stdout.write(self.style.SUCCESS(f'{label}: {created} catalogue entries loaded.'))
