"""Pagination commune de l'API."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Pagination par page avec taille ajustable dans une limite raisonnable."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100
