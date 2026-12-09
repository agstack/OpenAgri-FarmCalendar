#!/usr/bin/env python
"""Example of a bulk upload: animals with their lactation records, sent to the Farm Calendar through GateKeeper.

Usage: bulk_request_example.py <username> <password> <json_file>. The script signs in at a GateKeeper on localhost:8001,
posts the JSON file (as made by translate_to_fc_data.py) to /api/v1/bulk/animal-lactating-activities/ through
GateKeeper's proxy and prints the reply.
"""

import json
import requests
from typing import List, Dict, Any


GATEKEEPER_BASE_URL = 'http://localhost:8001'
LOGIN_URL = url = f"{GATEKEEPER_BASE_URL}/api/login/"
SERVICE_BASE_URL = f'{GATEKEEPER_BASE_URL}/api/proxy/farmcalendar'
API_ENDPOINT = '/api/v1/bulk/animal-lactating-activities/'
API_URL = f'{SERVICE_BASE_URL}{API_ENDPOINT}'


def get_auth_token(username, passsword):
    """Signs in at GateKeeper with a username and password and returns the access token."""
    data = {
        "username": username,
        "password": passsword
    }
    response = requests.post(url, data=data, timeout=60)

    if response.status_code == 200:
        # Extract tokens from the JSON response
        tokens = response.json()
        token = tokens.get("access")

    return token


def send_bulk_request(bulk_data: List[Dict[str, Any]], auth_token):
    """Sends bulk request to API."""
    headers = {
        'Authorization': f'Bearer {auth_token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }

    response = requests.post(API_URL, json=bulk_data, headers=headers, timeout=60)
    return response


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 4:
        print("Usage: python script.py <username> <password> <json_file_path>")
        print("Example: python script.py admin admin farm_calendar_animals_bulk.json")
        sys.exit(1)

    username = sys.argv[1]
    password = sys.argv[2]
    json_file_path = sys.argv[3]

    with open(json_file_path, 'r') as f:
        bulk_data = json.load(f)

    # Generate token
    auth_token = get_auth_token(username, password)

    # Send request
    response = send_bulk_request(bulk_data, auth_token)

    print(f"Status: {response.status_code}")
    if response.status_code == 201:
        print(json.dumps(response.json(), indent=4))
    else:
        print(f"Error: {response.text}")
