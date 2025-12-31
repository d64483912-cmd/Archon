"""
SupabasePageRepository - Supabase implementation of IPageRepository.

Uses the Supabase Python client with RPC calls for vector similarity search.
This is the current production backend for Archon.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import IPageRepository
from ...domain.models import CrawledPage, PageMetadata, SearchResult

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


class SupabasePageRepository(IPageRepository):
    """
    Supabase implementation of page repository.

    Uses Supabase client for CRUD operations and RPC for vector search.

    Tables:
        - archon_crawled_pages: Document chunks with embeddings
        - archon_page_metadata: Full page content

    RPC Functions:
        - match_archon_crawled_pages: Vector similarity search
    """

    # Table names
    CHUNKS_TABLE = "archon_crawled_pages"
    PAGES_TABLE = "archon_page_metadata"

    # RPC functions for search
    SEARCH_RPC = "match_archon_crawled_pages"
    HYBRID_SEARCH_RPC = "hybrid_search_archon_crawled_pages"

    # Similarity threshold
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
    # Chunk Operations
    # =========================================================================

    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """
        Perform vector similarity search using RPC.

        Calls match_archon_crawled_pages RPC function.
        """
        try:
            # Build RPC parameters
            rpc_params: dict[str, Any] = {
                "query_embedding": embedding,
                "match_count": match_count,
            }

            # Add source filter
            if source_filter:
                rpc_params["source_filter"] = source_filter
                rpc_params["filter"] = metadata_filter or {}
            else:
                rpc_params["filter"] = metadata_filter or {}

            # Execute search
            response = self._client.rpc(self.SEARCH_RPC, rpc_params).execute()

            # Convert to SearchResult objects
            results = []
            if response.data:
                for row in response.data:
                    similarity = float(row.get("similarity", 0.0))

                    # Filter by threshold
                    if similarity < self.SIMILARITY_THRESHOLD:
                        continue

                    results.append(SearchResult.from_rpc_result(row))

            return results

        except Exception as e:
            # Log error but return empty results for resilience
            logger.error(
                "Vector search failed: %s (match_count=%d, source_filter=%s)",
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
    ) -> list[SearchResult]:
        """
        Perform hybrid search combining vector and full-text search.

        Calls hybrid_search_archon_crawled_pages RPC function.
        """
        try:
            # Build RPC parameters
            rpc_params: dict[str, Any] = {
                "query_embedding": embedding,
                "query_text": query_text,
                "match_count": match_count,
            }

            # Add source filter
            if source_filter:
                rpc_params["source_filter"] = source_filter

            rpc_params["filter"] = metadata_filter or {}

            # Execute search
            response = self._client.rpc(self.HYBRID_SEARCH_RPC, rpc_params).execute()

            # Convert to SearchResult objects
            results = []
            if response.data:
                for row in response.data:
                    similarity = float(row.get("similarity", 0.0))

                    # Filter by threshold
                    if similarity < self.SIMILARITY_THRESHOLD:
                        continue

                    results.append(SearchResult.from_rpc_result(row))

            return results

        except Exception as e:
            logger.error(
                "Hybrid search failed: %s (query=%s, match_count=%d, source_filter=%s)",
                e,
                query_text[:50] if query_text else "",
                match_count,
                source_filter,
                exc_info=True,
            )
            return []

    async def insert_chunk(self, chunk: CrawledPage) -> str:
        """Insert a single chunk."""
        data = chunk.to_insert_dict()

        response = self._client.table(self.CHUNKS_TABLE).insert(data).execute()

        if response.data and len(response.data) > 0:
            return str(response.data[0].get("id", ""))

        raise RuntimeError(
            f"Failed to insert chunk - no ID returned (url={chunk.url}, source_id={chunk.source_id})"
        )

    async def insert_chunks_batch(
        self,
        chunks: list[CrawledPage],
        embedding_column: str | None = None,
    ) -> int:
        """Insert multiple chunks in a batch."""
        if not chunks:
            return 0

        data = [chunk.to_insert_dict(embedding_column) for chunk in chunks]

        response = self._client.table(self.CHUNKS_TABLE).insert(data).execute()

        return len(response.data) if response.data else 0

    async def delete_chunks_by_url(self, urls: list[str]) -> int:
        """Delete chunks by URL."""
        if not urls:
            return 0

        response = self._client.table(self.CHUNKS_TABLE).delete().in_("url", urls).execute()

        return len(response.data) if response.data else 0

    async def delete_chunks_by_source(self, source_id: str) -> int:
        """Delete all chunks for a source."""
        response = self._client.table(self.CHUNKS_TABLE).delete().eq("source_id", source_id).execute()

        return len(response.data) if response.data else 0

    async def get_chunk_by_id(self, chunk_id: str) -> CrawledPage | None:
        """Get a chunk by ID."""
        response = self._client.table(self.CHUNKS_TABLE).select("*").eq("id", chunk_id).single().execute()

        if not response.data:
            return None

        return self._row_to_crawled_page(response.data)

    async def count_chunks(self, source_id: str | None = None) -> int:
        """Count chunks, optionally filtered by source."""
        query = self._client.table(self.CHUNKS_TABLE).select("*", count="exact")

        if source_id:
            query = query.eq("source_id", source_id)

        response = query.execute()
        return response.count or 0

    async def list_chunks_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
        domain_filter: str | None = None,
    ) -> tuple[list[CrawledPage], int]:
        """List chunks with pagination."""
        # Get total count
        count_query = self._client.table(self.CHUNKS_TABLE).select("id", count="exact", head=True)
        count_query = count_query.eq("source_id", source_id)

        if domain_filter:
            count_query = count_query.ilike("url", f"%{domain_filter}%")

        count_result = count_query.execute()
        total = count_result.count if hasattr(count_result, "count") else 0

        # Get paginated results
        offset = (page - 1) * per_page
        query = self._client.table(self.CHUNKS_TABLE).select("id, source_id, content, metadata, url, chunk_number, page_id")
        query = query.eq("source_id", source_id)

        if domain_filter:
            query = query.ilike("url", f"%{domain_filter}%")

        query = query.order("url", desc=False).order("id", desc=False)
        query = query.range(offset, offset + per_page - 1)

        result = query.execute()

        chunks = []
        if result.data:
            for row in result.data:
                chunks.append(self._row_to_crawled_page(row))

        return chunks, total

    # =========================================================================
    # Page Operations
    # =========================================================================

    async def upsert_page(self, page: PageMetadata) -> str:
        """Insert or update a page."""
        data = page.to_insert_dict()

        response = self._client.table(self.PAGES_TABLE).upsert(data, on_conflict="url").execute()

        if response.data and len(response.data) > 0:
            return str(response.data[0].get("id", ""))

        raise RuntimeError(
            f"Failed to upsert page - no ID returned (url={page.url}, source_id={page.source_id})"
        )

    async def upsert_pages_batch(self, pages: list[PageMetadata]) -> dict[str, str]:
        """Upsert multiple pages and return url->id mapping."""
        if not pages:
            return {}

        data = [page.to_insert_dict() for page in pages]

        response = self._client.table(self.PAGES_TABLE).upsert(data, on_conflict="url").execute()

        result = {}
        if response.data:
            for row in response.data:
                url = row.get("url")
                page_id = row.get("id")
                if url and page_id:
                    result[url] = page_id

        return result

    async def get_page_by_url(self, url: str) -> PageMetadata | None:
        """Get a page by URL."""
        response = self._client.table(self.PAGES_TABLE).select("*").eq("url", url).single().execute()

        if not response.data:
            return None

        return self._row_to_page_metadata(response.data)

    async def get_page_by_id(self, page_id: str) -> PageMetadata | None:
        """Get a page by ID."""
        response = self._client.table(self.PAGES_TABLE).select("*").eq("id", page_id).single().execute()

        if not response.data:
            return None

        return self._row_to_page_metadata(response.data)

    async def list_pages_by_source(
        self,
        source_id: str,
        section_filter: str | None = None,
    ) -> list[PageMetadata]:
        """List all pages for a source."""
        query = self._client.table(self.PAGES_TABLE).select("*").eq("source_id", source_id)

        if section_filter:
            query = query.eq("section_title", section_filter)

        response = query.execute()

        results = []
        if response.data:
            for row in response.data:
                results.append(self._row_to_page_metadata(row))

        return results

    async def delete_pages_by_source(self, source_id: str) -> int:
        """Delete all pages for a source."""
        response = self._client.table(self.PAGES_TABLE).delete().eq("source_id", source_id).execute()

        return len(response.data) if response.data else 0

    async def update_chunk_count(self, page_id: str, chunk_count: int) -> None:
        """Update the chunk_count for a page."""
        self._client.table(self.PAGES_TABLE).update({"chunk_count": chunk_count}).eq("id", page_id).execute()

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def list_unique_urls(self, source_id: str | None = None) -> list[str]:
        """List unique URLs in chunks."""
        query = self._client.table(self.CHUNKS_TABLE).select("url")

        if source_id:
            query = query.eq("source_id", source_id)

        response = query.execute()

        urls = set()
        if response.data:
            for row in response.data:
                url = row.get("url")
                if url:
                    urls.add(url)

        return list(urls)

    async def get_first_urls_by_sources(self, source_ids: list[str]) -> dict[str, str]:
        """Get the first (earliest created) URL for each source."""
        if not source_ids:
            return {}

        result = (
            self._client.table(self.CHUNKS_TABLE)
            .select("source_id, url")
            .in_("source_id", source_ids)
            .order("created_at", desc=False)
            .execute()
        )

        # Group by source_id, keeping first URL for each
        urls = {}
        for item in result.data or []:
            source_id = item.get("source_id")
            if source_id and source_id not in urls:
                urls[source_id] = item.get("url", f"source://{source_id}")

        # Provide defaults for any missing
        for source_id in source_ids:
            if source_id not in urls:
                urls[source_id] = f"source://{source_id}"

        return urls

    async def health_check(self) -> bool:
        """Check if Supabase connection is healthy."""
        try:
            # Simple query to verify connection
            self._client.table(self.CHUNKS_TABLE).select("id").limit(1).execute()
            return True
        except Exception:
            return False

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _row_to_crawled_page(self, row: dict[str, Any]) -> CrawledPage:
        """Convert database row to CrawledPage model."""
        return CrawledPage(
            id=row.get("id"),
            source_id=row.get("source_id", ""),
            page_id=row.get("page_id"),
            url=row.get("url", ""),
            chunk_number=row.get("chunk_number", 0),
            content=row.get("content", ""),
            metadata=row.get("metadata", {}),
            embedding_model=row.get("embedding_model"),
            embedding_dimension=row.get("embedding_dimension"),
            embedding=row.get("embedding"),
            embedding_768=row.get("embedding_768"),
            embedding_1024=row.get("embedding_1024"),
            embedding_1536=row.get("embedding_1536"),
            embedding_3072=row.get("embedding_3072"),
        )

    def _row_to_page_metadata(self, row: dict[str, Any]) -> PageMetadata:
        """Convert database row to PageMetadata model."""
        return PageMetadata(
            id=row.get("id"),
            source_id=row.get("source_id", ""),
            url=row.get("url", ""),
            full_content=row.get("full_content", ""),
            section_title=row.get("section_title"),
            section_order=row.get("section_order", 0),
            word_count=row.get("word_count", 0),
            char_count=row.get("char_count", 0),
            chunk_count=row.get("chunk_count", 0),
            metadata=row.get("metadata", {}),
        )
