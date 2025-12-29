"""
Core module for database abstraction layer.

This module provides a clean architecture for database operations,
enabling switching between Supabase, PostgreSQL, and in-memory backends.

Architecture:
    - domain/models: Pydantic data models (CrawledPage, PageMetadata, SearchResult)
    - domain/interfaces: Abstract repository and service interfaces
    - infrastructure: Concrete implementations (Supabase, Postgres, Memory)
    - container: Dependency injection container

Usage:
    from src.core import get_page_repository, get_embedding_service

    repository = get_page_repository()
    results = await repository.search_similar(embedding, match_count=10)
"""

from .container import (
    configure,
    get_embedding_service,
    get_page_repository,
    override_embedding_service,
    override_repository,
    reset,
)
from .domain import (
    CrawledPage,
    IEmbeddingService,
    IPageRepository,
    PageMetadata,
    SearchResult,
)

__all__ = [
    # Domain Models
    "CrawledPage",
    "PageMetadata",
    "SearchResult",
    # Interfaces
    "IPageRepository",
    "IEmbeddingService",
    # Container functions
    "get_page_repository",
    "get_embedding_service",
    "configure",
    "reset",
    "override_repository",
    "override_embedding_service",
]
