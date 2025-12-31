"""
ICodeExampleRepository interface - Abstract contract for code example storage.

This interface defines all operations for storing and retrieving
code examples (archon_code_examples table). Implementations exist for
Supabase, PostgreSQL, and in-memory backends.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models.code_example import CodeExample, CodeExampleSearchResult


class ICodeExampleRepository(ABC):
    """
    Abstract repository for code example operations.

    Implementations:
        - SupabaseCodeExampleRepository: Uses Supabase client with RPC
        - PostgresCodeExampleRepository: Uses asyncpg with pgvector
        - InMemoryCodeExampleRepository: For unit testing

    All methods are async to support both sync and async backends.
    """

    # =========================================================================
    # Search Operations
    # =========================================================================

    @abstractmethod
    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[CodeExampleSearchResult]:
        """
        Perform vector similarity search on code examples.

        Args:
            embedding: Query embedding vector
            match_count: Maximum results to return
            source_filter: Optional source_id to filter by
            metadata_filter: Optional metadata filters

        Returns:
            List of CodeExampleSearchResult ordered by similarity (descending)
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
    ) -> list[CodeExampleSearchResult]:
        """
        Perform hybrid search combining vector and full-text search.

        Args:
            embedding: Query embedding vector
            query_text: Text query for keyword matching
            match_count: Maximum results to return
            source_filter: Optional source_id to filter by
            metadata_filter: Optional metadata filters

        Returns:
            List of CodeExampleSearchResult ordered by combined score
        """
        pass

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    @abstractmethod
    async def insert(self, code_example: CodeExample) -> int:
        """
        Insert a single code example.

        Args:
            code_example: CodeExample to insert

        Returns:
            ID of inserted code example
        """
        pass

    @abstractmethod
    async def insert_batch(
        self,
        code_examples: list[CodeExample],
        embedding_column: str | None = None,
    ) -> int:
        """
        Insert multiple code examples in a batch.

        Args:
            code_examples: List of CodeExample to insert
            embedding_column: Specific embedding column to use

        Returns:
            Number of code examples inserted
        """
        pass

    @abstractmethod
    async def get_by_id(self, code_example_id: int) -> CodeExample | None:
        """
        Get a code example by ID.

        Args:
            code_example_id: Code example ID

        Returns:
            CodeExample or None if not found
        """
        pass

    @abstractmethod
    async def get_by_url(self, url: str) -> list[CodeExample]:
        """
        Get all code examples for a URL.

        Args:
            url: Source URL

        Returns:
            List of code examples from that URL
        """
        pass

    @abstractmethod
    async def get_by_source(self, source_id: str) -> list[CodeExample]:
        """
        Get all code examples for a source.

        Args:
            source_id: Source identifier

        Returns:
            List of code examples from that source
        """
        pass

    # =========================================================================
    # Delete Operations
    # =========================================================================

    @abstractmethod
    async def delete_by_url(self, urls: list[str]) -> int:
        """
        Delete code examples by URL.

        Args:
            urls: List of URLs to delete

        Returns:
            Number of code examples deleted
        """
        pass

    @abstractmethod
    async def delete_by_source(self, source_id: str) -> int:
        """
        Delete all code examples for a source.

        Args:
            source_id: Source ID to delete

        Returns:
            Number of code examples deleted
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def count(self, source_id: str | None = None) -> int:
        """
        Count code examples, optionally filtered by source.

        Args:
            source_id: Optional source filter

        Returns:
            Number of code examples
        """
        pass

    @abstractmethod
    async def list_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple[list[CodeExample], int]:
        """
        List code examples with pagination.

        Args:
            source_id: Source ID to filter by
            page: Page number (1-based)
            per_page: Items per page

        Returns:
            Tuple of (code examples list, total count)
        """
        pass

    @abstractmethod
    async def list_languages(self) -> list[str]:
        """
        List all unique programming languages in code examples.

        Returns:
            List of language strings from metadata
        """
        pass

    @abstractmethod
    async def get_statistics(self, source_id: str) -> dict[str, Any]:
        """
        Get statistics for code examples in a source.

        Args:
            source_id: Source ID

        Returns:
            Dictionary with count, languages, etc.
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
