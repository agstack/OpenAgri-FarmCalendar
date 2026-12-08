#!/usr/bin/env python
"""Runs the Farm Calendar with the Waitress server; entrypoint.sh starts it.

APP_HOST, APP_PORT and LOGGING_LEVEL set the address (default 0.0.0.0:8002) and the log level. The log goes to
logs/waitress.log and Python warnings are ignored.
"""

import logging
import warnings
import os

from waitress import serve
from farm_calendar.wsgi import application

host = os.getenv('APP_HOST', '0.0.0.0')
port = int(os.getenv('APP_PORT', '8002'))
LOGGING_LEVEL = os.getenv('LOGGING_LEVEL', 'INFO')


logging.basicConfig(filename='logs/waitress.log', level=getattr(logging, LOGGING_LEVEL))

warnings.filterwarnings("ignore")

serve(application, host=host, port=port)
