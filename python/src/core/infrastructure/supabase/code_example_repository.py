"""
SupabaseCodeExampleRepository - Supabase implementation of ICodeExampleRepository.

Uses the Supabase Python client with RPC calls for vector similarity search.
This is the current production backend for Archon.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import ICodeExampleRepository
from ...domain.models import CodeExample, CodeExampleSearchResult

logger = logging.getLogger(__name__)


def _get_supabase_client() -> Client:
    """
    Get a Supabase client instance.

    Returns:
        Supabase client instance

    Raises:
        ValueError: If environment variables are not set
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")

    if not url or not key:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set in environment variables")

    return create_client(url, key)


class SupabaseCodeExampleRepository(ICodeExampleRepository):
    """
    Supabase implementation of code example repository.

    Uses Supabase client for CRUD operations and RPC for vector search.

    Table:
        - archon_code_examples: Code snippets with embeddings

    RPC Functions:
        - match_archon_code_examples: Vector similarity search
        - hybrid_search_archon_code_examples: Combined vector + full-text search
    """

    TABLE = "archon_code_examples"
    SEARCH_RPC = "match_archon_code_examples"
    HYBRID_SEARCH_RPC = "hybrid_search_archon_code_examples"
    SIMILARITY_THRESHOLD = 0.05

    def __init__(self, client: Client | None = None):
        """
        Initialize repository.

        Args:
            client: Optional Supabase client. If not provided,
                   creates one from environment variables.
        """
        self._client = client or _get_supabase_client()

    @property
    def client(self) -> Client:
        """Get the Supabase client."""
        return self._client

    # =========================================================================
    # Search Operations
    # =========================================================================

    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[CodeExampleSearchResult]:
        """Perform vector similarity search using RPC."""
        try:
            rpc_params: dict[str, Any] = {
                "query_embedding": embedding,
                "match_count": match_count,
            }

            if source_filter:
                rpc_params["source_filter"] = source_filter
                rpc_params["filter"] = metadata_filter or {}
            else:
                rpc_params["filter"] = metadata_filter or {}

            response = self._client.rpc(self.SEARCH_RPC, rpc_params).execute()

            results = []
            if response.data:
                for row in response.data:
                    similarity = float(row.get("similarity", 0.0))
                    if similarity < self.SIMILARITY_THRESHOLD:
                        continue
                    results.append(CodeExampleSearchResult.from_rpc_result(row))

            return results

        except Exception as e:
            logger.error(
                "Code example search failed: %s (match_count=%d, source_filter=%s)",
                e,
                match_count,
                source_filter,
                exc_info=True,
            )
            return []

    async def hybrid_search(
        self,
        embedding: list[float],
        query_text: str,
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[CodeExampleSearchResult]:
        """Perform hybrid search combining vector and full-text search."""
        try:
            rpc_params: dict[str, Any] = {
                "query_embedding": embedding,
                "query_text": query_text,
                "match_count": match_count,
            }

            if source_filter:
                rpc_params["source_filter"] = source_filter

            rpc_params["filter"] = metadata_filter or {}

            response = self._client.rpc(self.HYBRID_SEARCH_RPC, rpc_params).execute()

            results = []
            if response.data:
                for row in response.data:
                    similarity = float(row.get("similarity", 0.0))
                    if similarity < self.SIMILARITY_THRESHOLD:
                        continue
                    results.append(CodeExampleSearchResult.from_rpc_result(row))

            return results

        except Exception as e:
            logger.error(
                "Hybrid code search failed: %s (query=%s, source=%s)",
                e,
                query_text[:50] if query_text else "",
                source_filter,
                exc_info=True,
            )
            return []

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    async def insert(self, code_example: CodeExample) -> int:
        """Insert a single code example."""
        data = code_example.to_insert_dict()

        response = self._client.table(self.TABLE).insert(data).execute()

        if response.data and len(response.data) > 0:
            return response.data[0].get("id", 0)

        raise RuntimeError(f"Failed to insert code example - no ID returned (url={code_example.url})")

    async def insert_batch(
        self,
        code_examples: list[CodeExample],
        embedding_column: str | None = None,
    ) -> int:
        """Insert multiple code examples in a batch."""
        if not code_examples:
            return 0

        data = [example.to_insert_dict(embedding_column) for example in code_examples]

        response = self._client.table(self.TABLE).insert(data).execute()

        return len(response.data) if response.data else 0

    async def get_by_id(self, code_example_id: int) -> CodeExample | None:
        """Get a code example by ID."""
        response = self._client.table(self.TABLE).select("*").eq("id", code_example_id).single().execute()

        if not response.data:
            return None

        return CodeExample.from_db_row(response.data)

    async def get_by_url(self, url: str) -> list[CodeExample]:
        """Get all code examples for a URL."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("url", url)
            .order("chunk_number")
            .execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(CodeExample.from_db_row(row))

        return results

    async def get_by_source(self, source_id: str) -> list[CodeExample]:
        """Get all code examples for a source."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("source_id", source_id)
            .order("chunk_number")
            .execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(CodeExample.from_db_row(row))

        return results

    # =========================================================================
    # Delete Operations
    # =========================================================================

    async def delete_by_url(self, urls: list[str]) -> int:
        """Delete code examples by URL."""
        if not urls:
            return 0

        response = self._client.table(self.TABLE).delete().in_("url", urls).execute()

        return len(response.data) if response.data else 0

    async def delete_by_source(self, source_id: str) -> int:
        """Delete all code examples for a source."""
        response = self._client.table(self.TABLE).delete().eq("source_id", source_id).execute()

        return len(response.data) if response.data else 0

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count(self, source_id: str | None = None) -> int:
        """Count code examples, optionally filtered by source."""
        query = self._client.table(self.TABLE).select("*", count="exact")

        if source_id:
            query = query.eq("source_id", source_id)

        response = query.execute()
        return response.count or 0

    async def list_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple[list["CodeExample"], int]:
        """List code examples with pagination."""
        from ...domain.models.code_example import CodeExample

        # Get total count
        count_result = (
            self._client.table(self.TABLE_NAME)
            .select("id", count="exact", head=True)
            .eq("source_id", source_id)
            .execute()
        )
        total = count_result.count if hasattr(count_result, "count") else 0

        # Get paginated results
        offset = (page - 1) * per_page
        result = (
            self._client.table(self.TABLE_NAME)
            .select("id, source_id, url, chunk_number, content, summary, metadata")
            .eq("source_id", source_id)
            .order("id", desc=False)
            .range(offset, offset + per_page - 1)
            .execute()
        )

        examples = []
        if result.data:
            for row in result.data:
                examples.append(CodeExample(
                    id=row.get("id"),
                    source_id=row.get("source_id", ""),
                    url=row.get("url", ""),
                    chunk_number=row.get("chunk_number", 0),
                    content=row.get("content", ""),
                    summary=row.get("summary", ""),
                    metadata=row.get("metadata", {}),
                ))

        return examples, total

    async def list_languages(self) -> list[str]:
        """List all unique programming languages in code examples."""
        response = self._client.table(self.TABLE).select("metadata").execute()

        languages = set()
        if response.data:
            for row in response.data:
                metadata = row.get("metadata", {})
                if isinstance(metadata, dict):
                    lang = metadata.get("language")
                    if lang:
                        languages.add(lang)

        return list(languages)

    async def get_statistics(self, source_id: str) -> dict[str, Any]:
        """Get statistics for code examples in a source."""
        count_response = (
            self._client.table(self.TABLE)
            .select("*", count="exact")
            .eq("source_id", source_id)
            .execute()
        )

        lang_response = (
            self._client.table(self.TABLE)
            .select("metadata")
            .eq("source_id", source_id)
            .execute()
        )

        languages = set()
        if lang_response.data:
            for row in lang_response.data:
                metadata = row.get("metadata", {})
                if isinstance(metadata, dict):
                    lang = metadata.get("language")
                    if lang:
                        languages.add(lang)

        return {
            "source_id": source_id,
            "count": count_response.count or 0,
            "languages": list(languages),
        }

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def health_check(self) -> bool:
        """Check if Supabase connection is healthy."""
        try:
            self._client.table(self.TABLE).select("id").limit(1).execute()
            return True
        except Exception:
            return False
