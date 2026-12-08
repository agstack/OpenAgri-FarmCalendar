"""Management command that registers the service's API endpoints with GateKeeper."""

import os
from yaml import load
try:
    from yaml import CLoader as Loader
except ImportError:
    from yaml import Loader

import logging

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings

import requests

# Seconds to wait for GateKeeper before giving up (the container then restarts and tries again).
GATEKEEPER_TIMEOUT_SECONDS = 30


# Set up logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class Command(BaseCommand):
    """Registers every endpoint of the API schema file with GateKeeper; entrypoint.sh runs it at start-up.

    Nothing happens when GATEKEEPER_ENDPOINT_REG_URL is not set.
    """
    help = "Register all endpoints for Swagger's API schema into gatekeeper, if gatekeeper is present"

    def login_to_gatekeeper(self):
        """Signs in to GateKeeper with the service's account and returns the access token.

        A reply other than 200 raises CommandError.
        """
        data = {
            "username": f"{settings.FARMCALENDAR_GATEKEEPER_USER}",
            "password": f"{settings.FARMCALENDAR_GATEKEEPER_PASSWORD}"
        }
        response = requests.post(settings.GATEKEEPER_API_LOGIN_URL, data=data, timeout=GATEKEEPER_TIMEOUT_SECONDS)
        if response.status_code != 200:
            raise CommandError(
                (
                 f'[Status Code {response.status_code}] '
                 f'Could not logging into gatekeeper "{settings.GATEKEEPER_API_LOGIN_URL}" '
                 f'with the provided username and password from "'
                 f'FARMCALENDAR_GATEKEEPER_USER and FARMCALENDAR_GATEKEEPER_PASSWORD."'
                )
            )
        resp_data = response.json()
        token = resp_data.get('access')
        return token

    def register_endpoints(self, endpoints):
        """Registers each endpoint with GateKeeper and logs the result.

        All endpoints are tried; if any failed, a CommandError at the end names them.
        """
        total_endpoints = len(endpoints)
        logger.info(f'Registering {total_endpoints} endpoints ...')

        failed_endpoints_reg = {}
        for endpoint_data in endpoints:
            endpoint = endpoint_data['endpoint']
            logger.debug(f'Will try to register endpoint with data: {endpoint_data}')
            req_headers = {'Authorization': f'Bearer {self.token}'}
            response = requests.post(settings.GATEKEEPER_ENDPOINT_REG_URL, json=endpoint_data, headers=req_headers,
                                     timeout=GATEKEEPER_TIMEOUT_SECONDS)
            if response.status_code in [200, 201]:
                logger.info(f'Successfully registered endpoint: {endpoint}')
            else:
                logger.error(f'Failed to register endpoint: {endpoint}')
                failed_endpoints_reg[endpoint] = endpoint_data
        if len(failed_endpoints_reg) > 0:
            raise CommandError(f'Failed to register {len(failed_endpoints_reg.keys())} endpoints: '
                               f'{list(failed_endpoints_reg.keys())}')


    def extract_params(self, method_data):
        """Returns the query parameters of one operation as "name={type}" strings."""
        params = []
        if 'parameters' in method_data:
            for param in method_data['parameters']:
                param_name = param['name']
                param_in_query = param.get('in','') == 'query'
                param_type = param['schema']['type']
                if param_in_query:
                    params.append(f"{param_name}={{{param_type}}}")
        return params

    def parse_endpoints(self):
        """Reads the API schema file and builds one GateKeeper registration per path.

        Each entry holds the service's internal URL and name, the path without its leading slash, its methods plus HEAD
        and OPTIONS, the API version and the query parameters of all its methods joined with "&". A missing schema file
        raises CommandError.
        """
        if not os.path.exists(settings.API_SCHEMA_FILE_PATH):
            raise CommandError(f'Missing API schema file used to register endpoints: {settings.API_SCHEMA_FILE_PATH}')

        schema = None
        with open(settings.API_SCHEMA_FILE_PATH, 'r') as file:
            schema = load(file, Loader=Loader)

        endpoint_data = []

        for path, methods in schema.get('paths', {}).items():
            if path.startswith('/'):
                path = path[1:]
            all_methods = [k.upper() for k in methods.keys()]
            all_methods.extend(['HEAD', 'OPTIONS'])
            combined_params = set()

            for method_data in methods.values():
                combined_params.update(self.extract_params(method_data))

            data = {
                "base_url": settings.INTERNAL_SERVICE_URL,
                "service_name": settings.INTERNAL_SERVICE_NAME,
                "endpoint": path,
                "methods": all_methods,
                "version": settings.SHORT_API_VERSION,
            }
            if len(combined_params) > 0:
                data['params'] = "&".join(combined_params)

            endpoint_data.append(data)

        return endpoint_data

    def handle(self, *_args, **_options):
        """Signs in to GateKeeper and registers all endpoints; nothing happens without GATEKEEPER_ENDPOINT_REG_URL."""
        logger.info('Checking if using GATEKEEPER...')
        if settings.GATEKEEPER_ENDPOINT_REG_URL is None:
            logger.info('No GATEKEEPER_ENDPOINT_REG_URL defined. Ignoring service endpoint registration...')
            return

        self.token = self.login_to_gatekeeper()
        endpoints = self.parse_endpoints()

        self.register_endpoints(endpoints)

        logger.info('Finished registering endpoints.')
