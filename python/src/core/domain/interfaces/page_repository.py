"""
IPageRepository interface - Abstract contract for page/chunk storage.

This interface defines all operations for storing and retrieving
documentation pages and their chunks. Implementations exist for
Supabase, PostgreSQL, and in-memory backends.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import CrawledPage, PageMetadata, SearchResult


class IPageRepository(ABC):
    """
    Abstract repository for page and chunk operations.

    Implementations:
        - SupabasePageRepository: Uses Supabase client with RPC
        - PostgresPageRepository: Uses asyncpg with pgvector
        - InMemoryPageRepository: For unit testing

    All methods are async to support both sync and async backends.
    """

    # =========================================================================
    # Chunk Operations (archon_crawled_pages)
    # =========================================================================

    @abstractmethod
    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """
        Perform vector similarity search on chunks.

        Args:
            embedding: Query embedding vector
            match_count: Maximum results to return
            source_filter: Optional source_id to filter by
            metadata_filter: Optional metadata filters

        Returns:
            List of SearchResult ordered by similarity (descending)
        """
        pass

    @abstractmethod
    async def hybrid_search(
        self,
        embedding: list[float],
        query_text: str,
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """
        Perform hybrid search combining vector and full-text search.

        Args:
            embedding: Query embedding vector
            query_text: Text query for keyword matching
            match_count: Maximum results to return
            source_filter: Optional source_id to filter by
            metadata_filter: Optional metadata filters

        Returns:
            List of SearchResult ordered by combined score, with match_type set
        """
        pass

    @abstractmethod
    async def insert_chunk(self, chunk: CrawledPage) -> str:
        """
        Insert a single chunk.

        Args:
            chunk: CrawledPage to insert

        Returns:
            ID of inserted chunk
        """
        pass

    @abstractmethod
    async def insert_chunks_batch(
        self,
        chunks: list[CrawledPage],
        embedding_column: str | None = None,
    ) -> int:
        """
        Insert multiple chunks in a batch.

        Args:
            chunks: List of CrawledPage to insert
            embedding_column: Specific embedding column to use

        Returns:
            Number of chunks inserted
        """
        pass

    @abstractmethod
    async def delete_chunks_by_url(self, urls: list[str]) -> int:
        """
        Delete chunks by URL.

        Args:
            urls: List of URLs to delete

        Returns:
            Number of chunks deleted
        """
        pass

    @abstractmethod
    async def delete_chunks_by_source(self, source_id: str) -> int:
        """
        Delete all chunks for a source.

        Args:
            source_id: Source ID to delete

        Returns:
            Number of chunks deleted
        """
        pass

    @abstractmethod
    async def get_chunk_by_id(self, chunk_id: str) -> CrawledPage | None:
        """
        Get a single chunk by ID.

        Args:
            chunk_id: Chunk UUID

        Returns:
            CrawledPage or None if not found
        """
        pass

    @abstractmethod
    async def count_chunks(self, source_id: str | None = None) -> int:
        """
        Count chunks, optionally filtered by source.

        Args:
            source_id: Optional source filter

        Returns:
            Number of chunks
        """
        pass

    @abstractmethod
    async def list_chunks_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
        domain_filter: str | None = None,
    ) -> tuple[list[CrawledPage], int]:
        """
        List chunks with pagination.

        Args:
            source_id: Source ID to filter by
            page: Page number (1-based)
            per_page: Items per page
            domain_filter: Optional URL domain filter

        Returns:
            Tuple of (chunks list, total count)
        """
        pass

    # =========================================================================
    # Page Operations (archon_page_metadata)
    # =========================================================================

    @abstractmethod
    async def upsert_page(self, page: PageMetadata) -> str:
        """
        Insert or update a page.

        Upserts based on URL uniqueness constraint.

        Args:
            page: PageMetadata to upsert

        Returns:
            ID of upserted page
        """
        pass

    @abstractmethod
    async def upsert_pages_batch(self, pages: list[PageMetadata]) -> dict[str, str]:
        """
        Upsert multiple pages in a batch.

        Args:
            pages: List of PageMetadata to upsert

        Returns:
            {url: page_id} mapping
        """
        pass

    @abstractmethod
    async def get_page_by_url(self, url: str) -> PageMetadata | None:
        """
        Get a page by URL.

        Args:
            url: Page URL

        Returns:
            PageMetadata or None if not found
        """
        pass

    @abstractmethod
    async def get_page_by_id(self, page_id: str) -> PageMetadata | None:
        """
        Get a page by ID.

        Args:
            page_id: Page UUID

        Returns:
            PageMetadata or None if not found
        """
        pass

    @abstractmethod
    async def list_pages_by_source(
        self,
        source_id: str,
        section_filter: str | None = None,
    ) -> list[PageMetadata]:
        """
        List all pages for a source.

        Args:
            source_id: Source ID
            section_filter: Optional section title filter

        Returns:
            List of PageMetadata
        """
        pass

    @abstractmethod
    async def delete_pages_by_source(self, source_id: str) -> int:
        """
        Delete all pages for a source.

        Args:
            source_id: Source ID

        Returns:
            Number of pages deleted
        """
        pass

    @abstractmethod
    async def update_chunk_count(self, page_id: str, chunk_count: int) -> None:
        """
        Update the chunk_count for a page.

        Called after chunking to update statistics.

        Args:
            page_id: Page UUID
            chunk_count: New chunk count
        """
        pass

    # =========================================================================
    # Utility Operations
    # =========================================================================

    @abstractmethod
    async def list_unique_urls(self, source_id: str | None = None) -> list[str]:
        """
        List unique URLs in chunks.

        Args:
            source_id: Optional source filter

        Returns:
            List of unique URLs
        """
        pass

    @abstractmethod
    async def get_first_urls_by_sources(self, source_ids: list[str]) -> dict[str, str]:
        """
        Get the first (earliest created) URL for each source.

        Used by summary service to provide representative URLs for sources.

        Args:
            source_ids: List of source IDs to get URLs for

        Returns:
            Dict mapping source_id to first URL (or default if none found)
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
