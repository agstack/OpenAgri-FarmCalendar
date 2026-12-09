# Contributing to Farm Calendar

Farm Calendar keeps the farm records of OpenAgri: farms, parcels, crops, animals, machines, fertilisers, pesticides
and every activity on the farm, served as JSON-LD that follows the OpenAgri Common Semantic Model (OCSM). The other
services (the dashboard, reporting, irrigation, weather, pest and disease) read and write these records, so changes
are kept small, tested and easy to review, and must not change the API by accident.

## Where

Open issues and pull requests at `openagri-eu/OpenAgri-FarmCalendar`, against `main`. Work from there is passed on
to the long-term copy at `agstack/OpenAgri-FarmCalendar` through pull requests.

Please report security problems privately as described in [SECURITY.md](SECURITY.md), never in a public issue.
Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Setting up

You need Python 3.12 (the version of the image) and PostgreSQL. `psycopg2` is built during installation, so the
PostgreSQL client headers (`libpq-dev` on Debian and Ubuntu) and a C compiler must be installed.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt ruff
```

The settings are read from the environment or from a `.env` file; `.env.sample` lists them and the README explains
them. For the tests you need at least `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY` and `JWT_SIGNING_KEY`.

## Before you open a pull request

GitHub runs these checks on every push and pull request (`.github/workflows/tests.yml`); run them first, from the
repository root:

```bash
ruff check .
python manage.py test
```

- Django creates and removes a separate test database, so the database user must be allowed to create databases.
  With the provided compose setup, `docker compose run --rm service python3 manage.py test` runs the tests in the
  service container.
- Add or change tests with the behaviour you change: in `apis/tests_*.py` for the API, or in the app's `tests.py`.
  The tests replace GateKeeper and the AgStack asset registry with fakes, so they need only PostgreSQL.
- A model change needs its migration: run `python manage.py makemigrations` and commit the new file;
  `python manage.py makemigrations --check --dry-run` must then report no changes.
- Keep the API output stable: field names, `@type` values and the shape of nested values are read by the other
  services. If a change to the API is intended, regenerate the description with
  `python manage.py spectacular --file schema.yml` and `python manage.py api_doc_output > API.md`, and say in the
  pull request what changes for the services that use it.
- Keep settings in the environment (`farm_calendar/settings.py` reads them) and document a new one in the README
  and `.env.sample`.
- Never log tokens or passwords, not even at debug level.
- Write commit messages as one short line that says what changes and why.

## Licence

The service is licensed under the Apache License 2.0. By contributing you agree that your contribution is
licensed under the same terms.
