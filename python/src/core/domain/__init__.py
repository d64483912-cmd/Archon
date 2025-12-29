"""
Domain layer - Models and Interfaces.

This layer defines the core business entities and contracts.
It has NO dependencies on infrastructure or external services.
"""

from .interfaces import IEmbeddingService, IPageRepository
from .models import CrawledPage, PageMetadata, SearchResult

__all__ = [
    # Models
    "CrawledPage",
    "PageMetadata",
    "SearchResult",
    # Interfaces
    "IPageRepository",
    "IEmbeddingService",
]
