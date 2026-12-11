"""GET /version: the commit this image was built from, for the GateKeeper's version check (no database needed)."""
from django.test import SimpleTestCase, override_settings


class VersionTests(SimpleTestCase):
    @override_settings(OPENAGRI_COMMIT='0a1b2c3d4e5f')
    def test_version_reports_the_commit_without_a_sign_in(self):
        response = self.client.get('/version/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'service': 'farmcalendar', 'commit': '0a1b2c3d4e5f'})

    @override_settings(OPENAGRI_COMMIT='0a1b2c3d4e5f')
    def test_also_without_the_slash(self):
        self.assertEqual(self.client.get('/version').status_code, 200)

    @override_settings(OPENAGRI_COMMIT='')
    def test_an_image_built_without_a_commit_says_so(self):
        self.assertEqual(self.client.get('/version/').json(), {'service': 'farmcalendar', 'commit': ''})

    def test_only_get(self):
        self.assertEqual(self.client.post('/version/').status_code, 405)

    def test_not_part_of_the_api_registered_with_the_gatekeeper(self):
        from django.urls import resolve
        self.assertEqual(resolve('/version/').url_name, 'version')
        self.assertFalse(resolve('/version/').route.startswith('api/'))
