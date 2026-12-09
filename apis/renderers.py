"""Response renderer that wraps the API output in a JSON-LD document with the OCSM context."""

from django.conf import settings

from rest_framework.renderers import JSONRenderer



class JSONLDRenderer(JSONRenderer):
    """Renderer for `application/ld+json` (format `jsonld`), the API's default response format."""
    media_type = 'application/ld+json'
    format = 'jsonld'

    def render(self, data, accepted_media_type=None, renderer_context=None):
        """Wraps the data in the OCSM `@context` (settings.OCSM_JSONLD_CONTEXT) and a `@graph` list.

        A single object becomes a one-item `@graph`. A paginated response keeps `count`, `next` and `previous`, and
        its `results` holds one `@context` and `@graph` object with the page's items. Responses to OPTIONS requests
        are left as plain JSON.
        """
        request = renderer_context.get('request', None)
        if request and request.method == 'OPTIONS':
            # If it's an OPTIONS request, do not return JSON-LD
            return super().render(data, accepted_media_type, renderer_context)

        ocsm_context = settings.OCSM_JSONLD_CONTEXT['@context'].copy()

        # should handle paginated responses differently?
        # Check if we are dealing with a paginated response
        if isinstance(data, dict) and 'results' in data:
            # Handle pagination and results separately
            context = {
                "count": data.get("count"),
                "next": data.get("next"),
                "previous": data.get("previous"),
                "results": [
                    {
                        "@context": ocsm_context,
                        "@graph": data["results"]
                    }
                ]
            }

        # Check if data is a list for @graph
        elif isinstance(data, list):
            context = {
                "@context": ocsm_context,
                "@graph": data  # Use the serialized items directly
            }
        else:
            context = {
                "@context": ocsm_context,
                "@graph": [data]  # Wrap single item in a list
            }
        return super().render(context, accepted_media_type, renderer_context)
