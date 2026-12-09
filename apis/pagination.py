"""Pagination for the API lists that page only on request (the fertiliser and pesticide catalogues)."""

from rest_framework.pagination import PageNumberPagination


class OptionalPageNumberPagination(PageNumberPagination):
    """Page-number pagination that only applies when the caller asks for it.

    Without ``page`` or ``page_size`` in the query string the full list is returned
    exactly as before, so existing clients keep working. With them, the response is
    the standard paginated shape: ``{count, next, previous, results}``.
    """

    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 500

    def paginate_queryset(self, queryset, request, view=None):
        """Pages the list only when the query string has `page` or `page_size`; otherwise returns None.

        None tells the view to send the full list, as it did before paging was added.
        """
        params = request.query_params
        if self.page_query_param not in params and self.page_size_query_param not in params:
            return None
        return super().paginate_queryset(queryset, request, view)
