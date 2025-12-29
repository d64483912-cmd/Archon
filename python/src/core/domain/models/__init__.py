"""
Domain models - Pure data structures.

These models represent the core business entities without any
infrastructure concerns. They use Pydantic for validation.
"""

from .crawled_page import CrawledPage
from .page_metadata import PageMetadata
from .search_result import SearchResult

__all__ = [
    "CrawledPage",
    "PageMetadata",
    "SearchResult",
]
