"""
ISourceRepository interface - Abstract contract for knowledge source storage.

This interface defines all operations for storing and retrieving
knowledge sources (archon_sources table). Sources are parent entities
for CrawledPage and CodeExample instances.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import Source


class ISourceRepository(ABC):
    """
    Abstract repository for knowledge source operations.

    Implementations:
        - SupabaseSourceRepository: Uses Supabase client
        - PostgresSourceRepository: Uses asyncpg
        - InMemorySourceRepository: For unit testing

    All methods are async to support both sync and async backends.
    """

    # =========================================================================
    # Query Operations
    # =========================================================================

    @abstractmethod
    async def get_all_sources(self) -> list[Source]:
        """
        Get all knowledge sources.

        Returns:
            List of all Source instances
        """
        pass

    @abstractmethod
    async def get_source_by_id(self, source_id: str) -> Source | None:
        """
        Get a source by its ID.

        Args:
            source_id: Unique source identifier

        Returns:
            Source or None if not found
        """
        pass

    @abstractmethod
    async def get_sources_by_ids(self, source_ids: list[str]) -> list[Source]:
        """
        Get multiple sources by their IDs.

        Args:
            source_ids: List of source identifiers

        Returns:
            List of found Source instances (may be fewer than requested)
        """
        pass

    @abstractmethod
    async def get_source_by_url(self, url: str) -> Source | None:
        """
        Get a source by its URL.

        Args:
            url: Source URL to search for

        Returns:
            Source or None if not found
        """
        pass

    @abstractmethod
    async def search_sources(
        self,
        query: str | None = None,
        knowledge_type: str | None = None,
    ) -> list[Source]:
        """
        Search sources by text query or knowledge type.

        Args:
            query: Optional text to search in title, summary, display_name
            knowledge_type: Optional filter by metadata.knowledge_type

        Returns:
            List of matching Source instances
        """
        pass

    @abstractmethod
    async def list_sources_paginated(
        self,
        page: int = 1,
        per_page: int = 20,
        knowledge_type: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Source], int]:
        """
        List sources with pagination and optional filters.

        Args:
            page: Page number (1-based)
            per_page: Items per page
            knowledge_type: Optional filter by metadata.knowledge_type
            search: Optional text to search in title, summary

        Returns:
            Tuple of (list of Source instances, total count)
        """
        pass

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    @abstractmethod
    async def create_source(self, source: Source) -> str:
        """
        Create a new source.

        Args:
            source: Source to create

        Returns:
            source_id of created source

        Raises:
            RuntimeError: If source with same source_id already exists
        """
        pass

    @abstractmethod
    async def upsert_source(self, source: Source) -> str:
        """
        Create or update a source.

        Uses source_id as the unique key for upsert.

        Args:
            source: Source to upsert

        Returns:
            source_id of upserted source
        """
        pass

    @abstractmethod
    async def update_source(
        self,
        source_id: str,
        updates: dict[str, Any],
    ) -> Source | None:
        """
        Update specific fields of a source.

        Args:
            source_id: Source to update
            updates: Dictionary of field -> value to update

        Returns:
            Updated Source or None if not found
        """
        pass

    @abstractmethod
    async def delete_source(self, source_id: str) -> bool:
        """
        Delete a source by ID.

        Note: This should cascade delete related pages and chunks
        or the caller should handle cleanup first.

        Args:
            source_id: Source to delete

        Returns:
            True if deleted, False if not found
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def count_sources(self, knowledge_type: str | None = None) -> int:
        """
        Count sources, optionally filtered by knowledge type.

        Args:
            knowledge_type: Optional filter by metadata.knowledge_type

        Returns:
            Number of sources
        """
        pass

    @abstractmethod
    async def get_source_statistics(self, source_id: str) -> dict[str, Any]:
        """
        Get statistics for a source.

        Args:
            source_id: Source to get stats for

        Returns:
            Dictionary with statistics (total_word_count, page_count, chunk_count, etc.)
        """
        pass

    # =========================================================================
    # Utility Operations
    # =========================================================================

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
