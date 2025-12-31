"""
SupabaseSourceRepository - Supabase implementation of ISourceRepository.

Uses the Supabase Python client for CRUD operations on archon_sources table.
This is the current production backend for Archon.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import ISourceRepository
from ...domain.models import Source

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


class SupabaseSourceRepository(ISourceRepository):
    """
    Supabase implementation of source repository.

    Uses Supabase client for CRUD operations on archon_sources.

    Table:
        - archon_sources: Knowledge sources
    """

    TABLE = "archon_sources"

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
    # Query Operations
    # =========================================================================

    async def get_all_sources(self) -> list[Source]:
        """Get all knowledge sources."""
        response = self._client.table(self.TABLE).select("*").order("created_at", desc=True).execute()

        results = []
        if response.data:
            for row in response.data:
                results.append(Source.from_db_row(row))

        return results

    async def get_source_by_id(self, source_id: str) -> Source | None:
        """Get a source by its ID."""
        response = self._client.table(self.TABLE).select("*").eq("source_id", source_id).single().execute()

        if not response.data:
            return None

        return Source.from_db_row(response.data)

    async def get_sources_by_ids(self, source_ids: list[str]) -> list[Source]:
        """Get multiple sources by their IDs."""
        if not source_ids:
            return []

        response = (
            self._client.table(self.TABLE)
            .select("*")
            .in_("source_id", source_ids)
            .order("created_at", desc=True)
            .execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(Source.from_db_row(row))

        return results

    async def get_source_by_url(self, url: str) -> Source | None:
        """Get a source by its URL."""
        response = self._client.table(self.TABLE).select("*").eq("source_url", url).single().execute()

        if not response.data:
            return None

        return Source.from_db_row(response.data)

    async def search_sources(
        self,
        query: str | None = None,
        knowledge_type: str | None = None,
    ) -> list[Source]:
        """Search sources by text query or knowledge type."""
        base_query = self._client.table(self.TABLE).select("*")

        if query:
            # Use ilike for case-insensitive search on multiple fields
            base_query = base_query.or_(
                f"title.ilike.%{query}%,summary.ilike.%{query}%,source_display_name.ilike.%{query}%"
            )

        if knowledge_type:
            base_query = base_query.eq("metadata->>knowledge_type", knowledge_type)

        response = base_query.order("created_at", desc=True).execute()

        results = []
        if response.data:
            for row in response.data:
                results.append(Source.from_db_row(row))

        return results

    async def list_sources_paginated(
        self,
        page: int = 1,
        per_page: int = 20,
        knowledge_type: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Source], int]:
        """List sources with pagination and optional filters."""
        # Build count query
        count_query = self._client.table(self.TABLE).select("*", count="exact", head=True)

        if knowledge_type:
            count_query = count_query.contains("metadata", {"knowledge_type": knowledge_type})

        if search:
            search_pattern = f"%{search}%"
            count_query = count_query.or_(
                f"title.ilike.{search_pattern},summary.ilike.{search_pattern}"
            )

        count_result = count_query.execute()
        total = count_result.count if hasattr(count_result, "count") and count_result.count else 0

        # Build main query
        query = self._client.table(self.TABLE).select(
            "source_id, title, summary, metadata, source_url, created_at, updated_at"
        )

        if knowledge_type:
            query = query.contains("metadata", {"knowledge_type": knowledge_type})

        if search:
            search_pattern = f"%{search}%"
            query = query.or_(
                f"title.ilike.{search_pattern},summary.ilike.{search_pattern}"
            )

        # Apply pagination
        start_idx = (page - 1) * per_page
        query = query.range(start_idx, start_idx + per_page - 1)
        query = query.order("updated_at", desc=True)

        result = query.execute()
        sources = []
        if result.data:
            for row in result.data:
                sources.append(Source.from_db_row(row))

        return sources, total

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def create_source(self, source: Source) -> str:
        """Create a new source."""
        data = source.to_insert_dict()

        response = self._client.table(self.TABLE).insert(data).execute()

        if response.data and len(response.data) > 0:
            return response.data[0].get("source_id", "")

        raise RuntimeError(f"Failed to create source - no ID returned (source_id={source.source_id})")

    async def upsert_source(self, source: Source) -> str:
        """Create or update a source."""
        data = source.to_insert_dict()

        response = self._client.table(self.TABLE).upsert(data, on_conflict="source_id").execute()

        if response.data and len(response.data) > 0:
            return response.data[0].get("source_id", "")

        raise RuntimeError(f"Failed to upsert source - no ID returned (source_id={source.source_id})")

    async def update_source(
        self,
        source_id: str,
        updates: dict[str, Any],
    ) -> Source | None:
        """Update specific fields of a source."""
        if not updates:
            return await self.get_source_by_id(source_id)

        response = self._client.table(self.TABLE).update(updates).eq("source_id", source_id).execute()

        if not response.data or len(response.data) == 0:
            return None

        return Source.from_db_row(response.data[0])

    async def delete_source(self, source_id: str) -> bool:
        """Delete a source by ID."""
        response = self._client.table(self.TABLE).delete().eq("source_id", source_id).execute()

        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_sources(self, knowledge_type: str | None = None) -> int:
        """Count sources, optionally filtered by knowledge type."""
        query = self._client.table(self.TABLE).select("*", count="exact")

        if knowledge_type:
            query = query.eq("metadata->>knowledge_type", knowledge_type)

        response = query.execute()
        return response.count or 0

    async def get_source_statistics(self, source_id: str) -> dict[str, Any]:
        """Get statistics for a source."""
        source = await self.get_source_by_id(source_id)
        if not source:
            return {}

        # Get page count
        page_response = (
            self._client.table("archon_page_metadata")
            .select("*", count="exact")
            .eq("source_id", source_id)
            .execute()
        )

        # Get chunk count
        chunk_response = (
            self._client.table("archon_crawled_pages")
            .select("*", count="exact")
            .eq("source_id", source_id)
            .execute()
        )

        return {
            "source_id": source_id,
            "total_word_count": source.total_word_count,
            "page_count": page_response.count or 0,
            "chunk_count": chunk_response.count or 0,
            "metadata": source.metadata,
        }

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def health_check(self) -> bool:
        """Check if Supabase connection is healthy."""
        try:
            self._client.table(self.TABLE).select("source_id").limit(1).execute()
            return True
        except Exception:
            return False
