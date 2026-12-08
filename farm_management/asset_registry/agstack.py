"""Client for the AgStack asset registry, which registers parcel boundaries and returns their geo IDs.

Run directly, it registers a sample boundary and prints the geo ID.
"""

from urllib.parse import urljoin
from django.conf import settings

import requests

# Seconds to wait for the AgStack asset registry before giving up.
AGSTACK_TIMEOUT_SECONDS = 30


class AgstackClient:
    """A simple client for interacting with the AgStack API."""

    def __init__(self):
        self.asset_api_url = settings.AGSTACK_ASSET_REGISTY_API_URL
        self.user = settings.AGSTACK_USER
        self.password = settings.AGSTACK_PASS
        self.access_token = None
        self.login_url = urljoin(self.asset_api_url, settings.AGSTACK_ENDPOINTS['login'])
        self.register_field_url = urljoin(self.asset_api_url, settings.AGSTACK_ENDPOINTS['register_field_boundary'])

    def _login(self):
        """Login with user/password and store the access token."""
        response = requests.post(
            self.login_url,
            data={"username": self.user, "password": self.password},
            timeout=AGSTACK_TIMEOUT_SECONDS,
        )
        self.access_token = response.json()["access_token"]

    def _ensure_access_token(self):
        """Makes sure we have an access token before making API calls."""
        if not self.access_token:
            self._login()

    def register_field_boundary(self, wkt_geometry):
        """Registers a WKT boundary with AgStack and returns its geo ID.

        Signs in first when there is no token yet; on a 401 reply or an "invalid token" message it signs in again and
        retries once. The geo ID is the reply's "Geo Id", or else the first of its "matched geo ids"; a reply with
        neither raises ValueError.
        """
        self._ensure_access_token()

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "X-FROM-ASSET-REGISTRY": "True",
            "Content-Type": "application/json"
        }

        data = {
            "wkt": wkt_geometry,
        }
        endpoint_url = self.register_field_url
        resp = requests.post(endpoint_url, json=data, headers=headers, timeout=AGSTACK_TIMEOUT_SECONDS)

        # If token expired/invalid, login again and retry once
        if resp.status_code == 401 or 'invalid token' in resp.json().get('message', '').lower():
            self._login()
            headers["Authorization"] = f"Bearer {self.access_token}"
            resp = requests.post(endpoint_url, json=data, headers=headers, timeout=AGSTACK_TIMEOUT_SECONDS)

        geo_id = None
        try:
            result = resp.json()
            if 'Geo Id' in result:
                geo_id = result['Geo Id']
            elif 'matched geo ids' in result:
                geo_id = result['matched geo ids'][0]
            else:
                raise ValueError("Invalid response from AgStack API")
        except Exception as e:  # not JSON, or not the expected fields
            raise ValueError("Invalid response from AgStack API") from e
        return geo_id


if __name__ == '__main__':
    client = AgstackClient()
    wkt_geometry = ("POLYGON((5.714800882907841 50.83967331197391,5.714729694830028 50.839206943235155,"
                    "5.716022320453463 50.839169065366434,5.715939892152838 50.83967094463168,"
                    "5.714800882907841 50.83967331197391))")
    print(client.register_field_boundary(wkt_geometry))
