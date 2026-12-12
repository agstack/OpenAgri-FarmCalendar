# OpenAgri Digital Farm Calendar
🇪🇺
*"This service was created in the context of OpenAgri project (https://horizon-openagri.eu/). OpenAgri has received funding from the EU’s Horizon Europe research and innovation programme under Grant Agreement no. 101134083."*


A Web User Interface (UI) is provided which allows the users the visualize and navigate through the farm calendar of activities and to facilitate the management of the farm assets.
Moreover, all these operations and farm assets can be managed through a REST API, which provides these resources in a linked data format (i.e., using JSON-LD) and conforms to the OpenAgri Common Semantic Model (OCSM).


## Prerequisites

Before you start, make sure Docker and Docker Compose are installed on your system.
Later versions of Docker also include now Docker Compose, but it is used as `docker compose` instead of `docker-compose`.

## Service Setup

### Setting up Configurations (.env file)
If you wish to start up this Farm Calendar service from this repository, you'll need to first copy the `.env.sample` file into a new file called `.env`, which will be the source of all configurations for this service, and its database.

In this new `.env` file you should change the configurations of the service to meet your deployment scenario. We strongly suggest changing configurations for the default usernames and passwords of the services used.

The details for the configuration variables that are not self-explanatory are:
* **DJANGO_SECRET_KEY**: Required. Django's secret key, used to sign sessions and the forms' security codes; a long random value, different for every installation and kept private.
* **POSTGRES_DB**, **POSTGRES_USER**, **POSTGRES_PASSWORD**, **POSTGRES_HOST** and **POSTGRES_PORT** (default `5432`): The PostgreSQL database the service keeps its data in; all but the port are required. The user needs the right to create databases only to run the tests.
* **DJANGO_DEBUG**: `False` by default. Set it to `True` only for local development: debug mode shows tracebacks, settings and the list of URLs on error pages. With it off, the service serves its own static files (collected at every start) for the Web UI and the admin.
* **GATEKEEPER_LOGIN_URL**: This should be set to the OpenAgri Gatekeeper login endpoint if you wish to use this as the authentication method. Alternativelly, not setting this variable will fall-back to a local session based user authentication on this FarmCalendar service.
* **JWT_SIGNING_KEY**: If using the Gatekeeper for authentication, this should be set to the JWT signing key used by the Gatekeeper.
* **JWT_COOKIE_NAME** (default `OpenAgriAuth`): Name of the auth cookie that will carry the JWT token (when using the Web User Interface). Eg: OpenAgriAuth. For the REST API endpoints, the JWT token is expected to be passed in the request header instead.
* **AUTO_CREATE_AUTH_USER**: True or False, if the FarmCalendar service should automatically create a user if it receives a request with an authenticated user token that does not exist in its local database. If set to false, it will not authenticate the non-existing local user, if its set to true (default) it will create the user and successfully authenticate it.
* **GATEKEEPER_INTERNAL_URL** (default `http://gatekeeper:8001/`): where this service reaches the Gatekeeper inside the deployment; `GATEKEEPER_API_LOGIN_URL` and `GATEKEEPER_ENDPOINT_REG_URL` default to its `api/login/` and `api/register_service/`.
* **GATEKEEPER_API_LOGIN_URL**, **GATEKEEPER_ENDPOINT_REG_URL**, **FARMCALENDAR_GATEKEEPER_USER** and **FARMCALENDAR_GATEKEEPER_PASSWORD**: Used when `GATEKEEPER_LOGIN_URL` is set (the user and password are required then). At every start the service logs into the Gatekeeper with this user and registers its API endpoints there, under the name `INTERNAL_SERVICE_NAME` (default `farmcalendar`) and the base URL `INTERNAL_SERVICE_URL` (default `http://<INTERNAL_SERVICE_NAME>:<APP_PORT>/`). If the login or a registration fails, the service does not start.
* **GATEKEEPER_LOGOUT_API_URL**: Optional. Gatekeeper API that is called when a user logs out of the Web UI.
* **EXTRA_ALLOWED_HOSTS**: Comma-separated host names, besides `localhost`, `127.0.0.1` and `[::1]`, under which the service may be reached (e.g. its container name or public domain). `CSRF_TRUSTED_ORIGINS` defaults to the `http://` and `https://` origins of these hosts.
* **REPORTING_API_ROOT** and **DISABLE_REPORTING**: The reports in the Web UI are produced by the OpenAgri Reporting service at `REPORTING_API_ROOT` (default `http://reporting:8006/api/v1/`). Set `DISABLE_REPORTING=True` to turn the reports off.
* **AGSTACK_ASSET_REGISTY_API_URL**, **AGSTACK_USER** and **AGSTACK_PASS**: Optional. When the URL is set, parcel boundaries are registered in the AgStack asset registry, with this user, to obtain their geo IDs; if that fails, a geo ID derived from the geometry is used instead (unless `AGSTACK_AUTO_FALLBACK=False`). Without the URL, the geo ID is always derived from the geometry.
* **AGSTACK_ENDPOINT_LOGIN** (default `/users/login`), **AGSTACK_ENDPOINT_REGISTER_FIELD_BOUNDARY** (default `/register-field-boundary`) and **AGSTACK_GEOID_PREFIX** (default `agstack:`): The asset registry's sign-in and registration paths, added to `AGSTACK_ASSET_REGISTY_API_URL`, and the prefix put before a geo ID that the registry gives. Only used when that URL is set.
* **JWT_LOCAL_USER_ID_FIELD** (default `username`): The field of the local user that is matched with the user ID in the Gatekeeper's token (its `user_id` claim).
* **POST_AUTH_TOKEN_ATTRIBUTE** (default `access_token`): The query-string parameter in which the Gatekeeper hands the token to the Web UI's `post_auth/` page after signing in. The Web UI keeps the token in the `JWT_COOKIE_NAME` cookie until the token expires; scripts in the page can't read that cookie.
* **DEFAULT_API_VERSION** (default `1.0.0`): The API version shown in the API description; its major number gives the path prefix (`1.0.0` → `/api/v1/`).
* **OCSM_JSONLD_CONTEXT_FILE**: The path of a local copy of the OCSM JSON-LD context (default: the copy in `apis/default_ocsm_context/v0/`). The responses currently refer to the published context, `https://w3id.org/ocsm/main-context.jsonld`, and don't read this file.
* **OPENAGRI_COMMIT**: Set by the image build to the commit the image was built from, and shown at `/version` for the Gatekeeper's version check; there is nothing to set by hand.

The provided `docker-compose.yml` passes every setting in `.env` to the service container (`env_file`), with `POSTGRES_HOST` pointing at its `db` service; the `.env` file itself is not copied into the image. Inside the container the service listens on `APP_PORT` (8002 if unset).

## Running
There is already a simple and ready to use `docker-compose.yml` file for your convinience. Nonetheless, you should be able to use the existing file as a base, and adapt it to your own deployment setup.

To run the service, execute the following command:
```
$ docker compose up -d
```

This starts a PostgreSQL container (`db`) and the Farm Calendar container (`service`), which uses the image `ghcr.io/${DOCKER_REGISTRY}/openagri-farmcalendar:${TAG}` (with the `.env.sample` values: `ghcr.io/openagri-eu/openagri-farmcalendar:latest`). To build the image from your local copy of the code instead, add `--build` to the command above.
At every start the service regenerates `schema.yml`, registers its endpoints in the Gatekeeper (if configured) and runs `initial_setup` (database migrations, static files, the built-in activity types, and the fertiliser and pesticide catalogue: 57,587 products from the Italian national registers in `farm_management/data/`, loaded once into empty tables by `python3 manage.py load_catalogue`).

## Stopping/Restarting

To stop the service related containers, run:

```commandline
docker compose stop
```
And to start again the stopped containers:

```commandline
docker compose start
```

To stop and remove the containers, use:

```commandline
docker-compose down
```

## Local Admin User (No Gatekeeper)
If you are not using the OpenAgri Gatekeeper service to provide authentication and user management, then you should remove the `GATEKEEPER_LOGIN_URL` configuration from your `.env` file. This will make your Farm Calendar service work with its own internal user authentication (using Django's auth and password process).

In this case, you need to first run the following for initial setup:
```
$ docker compose run --rm service python3 manage.py initial_setup
```

And then you can create your admin user by running:
```
$ docker compose run --rm service python3 manage.py createsuperuser
```
this will present you with inputs that will guide your creation of your admin user.


### Accessing your local Farm Calendar

After starting the services, the Farm Calendar Web UI will be available at: [http://localhost:8002/](http://localhost:8002/)

Meanwhile, the REST API root is available at: [http://localhost:8002/api/v1/](http://localhost:8002/api/v1/)

Both the Web UI and REST API are only available after login in in the OpenAgri Gatekeeper, or if no Gatekeeper is bying used, then username and password of the local admin user sould be used.

## Running Tests
The tests use Django's test runner against PostgreSQL. Django creates and removes a separate test database, so the database user must be allowed to create databases (the user of the provided `db` container is). With the provided compose setup, run:
```
$ docker compose run --rm service python3 manage.py test
```
`run_tests.sh` runs the same `manage.py test` command in a local Python environment.

GitHub runs the tests against PostgreSQL, and the code checks (`ruff check .`, configured in `ruff.toml`), on every push and pull request (`.github/workflows/tests.yml`). [CONTRIBUTING.md](CONTRIBUTING.md) explains how to run both locally.

# API Docs
## Overview
An overview of the endpoints provided by the FarmCalendar API can be seen at the [API.md](/API.md) file.
`API.md` is produced from `schema.yml` by `python3 manage.py api_doc_output` (both regenerated on 6 December 2026). A running service serves its current API specification at `/api/v1/schema/`, with a Swagger UI at [http://localhost:8002/api/v1/schema/swagger-ui/](http://localhost:8002/api/v1/schema/swagger-ui/) and ReDoc at `/api/v1/schema/redoc/`.

The `Fertilizers` and `Pesticides` catalogue endpoints accept the optional query parameters `search` (matched against name, active substance, target and description), `page` and `page_size` (default 50, at most 500). Without `page` or `page_size` they return the full list.
## Swagger Live Docs
The Swagger UI of a running service (above) always shows the current API specification.



# Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Please report security problems privately as described in [SECURITY.md](SECURITY.md), and follow the [code of conduct](CODE_OF_CONDUCT.md).

# License
This project code is licensed under the Apache License Version 2.0, see the LICENSE file for more details.
Please note that each service may have different licenses, which can be found their specific source code repository.
