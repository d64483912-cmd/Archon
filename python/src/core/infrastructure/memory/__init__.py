"""
In-memory infrastructure implementation.

Provides fast, isolated implementations for unit testing.
No external dependencies required.
"""

from .mock_embedding_service import MockEmbeddingService
from .page_repository import InMemoryPageRepository

__all__ = [
    "InMemoryPageRepository",
    "MockEmbeddingService",
]
