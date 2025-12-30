"""
Domain interfaces - Abstract contracts.

These interfaces define the contracts that infrastructure
implementations must fulfill. They enable dependency inversion
and make the system testable and backend-agnostic.
"""

from .embedding_service import EmbeddingError, IEmbeddingService
from .page_repository import IPageRepository

__all__ = [
    "IPageRepository",
    "IEmbeddingService",
    "EmbeddingError",
]
