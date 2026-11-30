from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    """Default paginator for all the list endpoints"""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100