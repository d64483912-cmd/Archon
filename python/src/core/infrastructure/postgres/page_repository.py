"""
PostgresPageRepository - PostgreSQL/pgvector implementation of IPageRepository.

Uses asyncpg for async database access and pgvector extension for vector similarity search.
This is a native PostgreSQL alternative to the Supabase backend.
"""

import json
import logging
import os
from typing import Any

import asyncpg

from ...domain.interfaces import IPageRepository
from ...domain.models import CrawledPage, PageMetadata, SearchResult

logger = logging.getLogger(__name__)


def _get_connection_string() -> str:
    """
    Build PostgreSQL connection string from environment.

    Supports two modes:
    - POSTGRES_URL: Complete connection URL
    - Individual variables: POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD

    Returns:
        PostgreSQL connection string

    Raises:
        ValueError: If required environment variables are missing
    """
    url = os.getenv("POSTGRES_URL")
    if url:
        return url

    host = os.getenv("POSTGRES_HOST")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "postgres")
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD", "")

    if not host or not user:
        raise ValueError(
            "PostgreSQL connection requires either POSTGRES_URL or "
            "POSTGRES_HOST and POSTGRES_USER environment variables"
        )

    return f"postgresql://{user}:{password}@{host}:{port}/{db}"


class PostgresPageRepository(IPageRepository):
    """
    PostgreSQL implementation of page repository.

    Uses asyncpg for async queries and pgvector for vector similarity search.
    Calls existing RPC function match_archon_crawled_pages_multi for vector search.

    Tables:
        - archon_crawled_pages: Document chunks with embeddings
        - archon_page_metadata: Full page content

    Environment Variables:
        - POSTGRES_URL: Complete connection URL, OR
        - POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    """

    # Table names (same as Supabase)
    CHUNKS_TABLE = "archon_crawled_pages"
    PAGES_TABLE = "archon_page_metadata"

    # Similarity threshold (same as Supabase)
    SIMILARITY_THRESHOLD = 0.05

    def __init__(self, pool: asyncpg.Pool | None = None):
        """
        Initialize repository.

        Args:
            pool: Optional asyncpg connection pool. If not provided,
                  creates one from environment variables on first use.
        """
        self._pool = pool
        self._connection_string = _get_connection_string() if pool is None else None
        self._initialized = pool is not None

    async def _ensure_pool(self) -> asyncpg.Pool:
        """
        Ensure connection pool is initialized.

        Creates pool on first use and registers pgvector codec.

        Returns:
            asyncpg connection pool
        """
        if self._pool is None:

            async def init_connection(conn):
                """Initialize each connection with type codecs."""
                # Register vector type codec for pgvector
                await conn.set_type_codec(
                    "vector",
                    encoder=lambda v: f"[{','.join(map(str, v))}]",
                    decoder=lambda s: [float(x) for x in s[1:-1].split(",")],
                    schema="public",
                    format="text",
                )
                # Register JSONB codec for proper dict handling
                await conn.set_type_codec(
                    "jsonb",
                    encoder=json.dumps,
                    decoder=json.loads,
                    schema="pg_catalog",
                    format="text",
                )

            self._pool = await asyncpg.create_pool(
                self._connection_string,
                min_size=2,
                max_size=10,
                init=init_connection,
            )
            self._initialized = True

        return self._pool

    # =========================================================================
    # Chunk Operations (archon_crawled_pages)
    # =========================================================================

    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """
        Perform vector similarity search using RPC function.

        Calls match_archon_crawled_pages_multi which handles multi-dimension embeddings.
        """
        try:
            pool = await self._ensure_pool()
            dimension = len(embedding)

            # Call existing RPC function for vector search
            # Note: Pass embedding as list - the type codec handles vector conversion
            # Pass metadata as dict - the type codec handles jsonb conversion
            query = """
                SELECT * FROM match_archon_crawled_pages_multi(
                    $1::vector, $2, $3, $4::jsonb, $5
                )
            """

            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    query,
                    embedding,  # query_embedding - codec handles conversion
                    dimension,  # embedding_dimension
                    match_count,  # match_count
                    metadata_filter or {},  # filter - codec handles conversion
                    source_filter,  # source_filter
                )

            # Convert to SearchResult objects
            results = []
            for row in rows:
                similarity = float(row["similarity"])

                # Filter by threshold
                if similarity < self.SIMILARITY_THRESHOLD:
                    continue

                results.append(SearchResult.from_postgres_row(dict(row), similarity))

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
            pool = await self._ensure_pool()
            dimension = len(embedding)

            # Call hybrid search RPC function
            query = """
                SELECT * FROM hybrid_search_archon_crawled_pages(
                    $1::vector, $2, $3, $4::jsonb, $5
                )
            """

            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    query,
                    embedding,  # query_embedding
                    query_text,  # query_text
                    match_count,  # match_count
                    metadata_filter or {},  # filter
                    source_filter,  # source_filter
                )

            # Convert to SearchResult objects
            results = []
            for row in rows:
                similarity = float(row["similarity"])

                # Filter by threshold
                if similarity < self.SIMILARITY_THRESHOLD:
                    continue

                result = SearchResult.from_postgres_row(dict(row), similarity)
                # Add match_type from hybrid search result
                if "match_type" in row:
                    result = result.model_copy(update={"match_type": row["match_type"]})
                results.append(result)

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
        """Insert a single chunk and return its ID.""'
        pool = await self._ensure_pool()
        data = chunk.to_insert_dict()

        # Build column and value lists dynamically
        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        # Note: embedding and jsonb conversions are handled by asyncpg type codecs
        # registered in init_connection()

        query = f"""
            INSERT INTO {self.CHUNKS_TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return str(row["id"])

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

        count = 0

        # Insert each chunk (each insert_chunk call manages its own connection)
        for chunk in chunks:
            try:
                await self.insert_chunk(chunk)
                count += 1
            except Exception as e:
                logger.error("Failed to insert chunk: %s", e)

        return count

    async def delete_chunks_by_url(self, urls: list[str]) -> int:
        """Delete chunks by URL."""
        if not urls:
            return 0

        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.CHUNKS_TABLE}
            WHERE url = ANY($1)
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, urls)

        return len(rows)

    async def delete_chunks_by_source(self, source_id: str) -> int:
        """Delete all chunks for a source."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.CHUNKS_TABLE}
            WHERE source_id = $1
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_id)

        return len(rows)

    async def get_chunk_by_id(self, chunk_id: str) -> CrawledPage | None:
        """Get a chunk by ID."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.CHUNKS_TABLE}
            WHERE id = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, int(chunk_id))

        if not row:
            return None

        return self._row_to_crawled_page(dict(row))

    async def count_chunks(self, source_id: str | None = None) -> int:
        """Count chunks, optionally filtered by source."""
        pool = await self._ensure_pool()

        if source_id:
            query = f"SELECT COUNT(*) FROM {self.CHUNKS_TABLE} WHERE source_id = $1"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, source_id)
        else:
            query = f"SELECT COUNT(*) FROM {self.CHUNKS_TABLE}"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query)

        return count or 0

    async def list_chunks_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
        domain_filter: str | None = None,
    ) -> tuple[list[CrawledPage], int]:
        """List chunks with pagination."""
        pool = await self._ensure_pool()

        # Build count query
        if domain_filter:
            count_query = f"""
                SELECT COUNT(*) FROM {self.CHUNKS_TABLE}
                WHERE source_id = $1 AND url ILIKE $2
            """
            count_params = [source_id, f"%{domain_filter}%"]
        else:
            count_query = f"""
                SELECT COUNT(*) FROM {self.CHUNKS_TABLE}
                WHERE source_id = $1
            """
            count_params = [source_id]

        async with pool.acquire() as conn:
            total = await conn.fetchval(count_query, *count_params) or 0

        # Build data query
        offset = (page - 1) * per_page
        if domain_filter:
            data_query = f"""
                SELECT id, source_id, content, metadata, url, chunk_number, page_id
                FROM {self.CHUNKS_TABLE}
                WHERE source_id = $1 AND url ILIKE $2
                ORDER BY url ASC, id ASC
                LIMIT $3 OFFSET $4
            """
            data_params = [source_id, f"%{domain_filter}%", per_page, offset]
        else:
            data_query = f"""
                SELECT id, source_id, content, metadata, url, chunk_number, page_id
                FROM {self.CHUNKS_TABLE}
                WHERE source_id = $1
                ORDER BY url ASC, id ASC
                LIMIT $2 OFFSET $3
            """
            data_params = [source_id, per_page, offset]

        async with pool.acquire() as conn:
            rows = await conn.fetch(data_query, *data_params)

        chunks = []
        for row in rows:
            chunks.append(self._row_to_crawled_page(dict(row)))

        return chunks, total

    # =========================================================================
    # Page Operations (archon_page_metadata)
    # =========================================================================

    async def upsert_page(self, page: PageMetadata) -> str:
        """Insert or update a page."""
        pool = await self._ensure_pool()
        data = page.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        # Note: jsonb conversion is handled by asyncpg type codec
        # registered in init_connection()

        # Build upsert query with ON CONFLICT
        update_cols = [f"{col} = EXCLUDED.{col}" for col in columns if col != "url"]

        query = f"""
            INSERT INTO {self.PAGES_TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            ON CONFLICT (url) DO UPDATE SET {', '.join(update_cols)}
            RETURNING id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return str(row["id"])

        raise RuntimeError(
            f"Failed to upsert page - no ID returned (url={page.url}, source_id={page.source_id})"
        )

    async def upsert_pages_batch(self, pages: list[PageMetadata]) -> dict[str, str]:
        """Upsert multiple pages and return url->id mapping."""
        if not pages:
            return {}

        result = {}
        for page in pages:
            try:
                page_id = await self.upsert_page(page)
                result[page.url] = page_id
            except Exception as e:
                logger.error("Failed to upsert page %s: %s", page.url, e)

        return result

    async def get_page_by_url(self, url: str) -> PageMetadata | None:
        """Get a page by URL."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.PAGES_TABLE}
            WHERE url = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, url)

        if not row:
            return None

        return self._row_to_page_metadata(dict(row))

    async def get_page_by_id(self, page_id: str) -> PageMetadata | None:
        """Get a page by ID."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.PAGES_TABLE}
            WHERE id = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, page_id)

        if not row:
            return None

        return self._row_to_page_metadata(dict(row))

    async def list_pages_by_source(
        self,
        source_id: str,
        section_filter: str | None = None,
    ) -> list[PageMetadata]:
        """List all pages for a source."""
        pool = await self._ensure_pool()

        if section_filter:
            query = f"""
                SELECT * FROM {self.PAGES_TABLE}
                WHERE source_id = $1 AND section_title = $2
            """
            async with pool.acquire() as conn:
                rows = await conn.fetch(query, source_id, section_filter)
        else:
            query = f"""
                SELECT * FROM {self.PAGES_TABLE}
                WHERE source_id = $1
            """
            async with pool.acquire() as conn:
                rows = await conn.fetch(query, source_id)

        return [self._row_to_page_metadata(dict(row)) for row in rows]

    async def delete_pages_by_source(self, source_id: str) -> int:
        """Delete all pages for a source."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.PAGES_TABLE}
            WHERE source_id = $1
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_id)

        return len(rows)

    async def update_chunk_count(self, page_id: str, chunk_count: int) -> None:
        """Update the chunk_count for a page."""
        pool = await self._ensure_pool()

        query = f"""
            UPDATE {self.PAGES_TABLE}
            SET chunk_count = $1
            WHERE id = $2
        """

        async with pool.acquire() as conn:
            await conn.execute(query, chunk_count, page_id)

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def list_unique_urls(self, source_id: str | None = None) -> list[str]:
        """List unique URLs in chunks."""
        pool = await self._ensure_pool()

        if source_id:
            query = f"""
                SELECT DISTINCT url FROM {self.CHUNKS_TABLE}
                WHERE source_id = $1
            """
            async with pool.acquire() as conn:
                rows = await conn.fetch(query, source_id)
        else:
            query = f"SELECT DISTINCT url FROM {self.CHUNKS_TABLE}"
            async with pool.acquire() as conn:
                rows = await conn.fetch(query)

        return [row["url"] for row in rows if row["url"]]

    async def get_first_urls_by_sources(self, source_ids: list[str]) -> dict[str, str]:
        """Get the first (earliest created) URL for each source."""
        if not source_ids:
            return {}

        pool = await self._ensure_pool()

        # Use DISTINCT ON to get first URL per source_id
        query = f"""
            SELECT DISTINCT ON (source_id) source_id, url
            FROM {self.CHUNKS_TABLE}
            WHERE source_id = ANY($1)
            ORDER BY source_id, created_at ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_ids)

        # Build result dict
        urls = {}
        for row in rows:
            source_id = row["source_id"]
            urls[source_id] = row["url"] or f"source://{source_id}"

        # Provide defaults for any missing
        for source_id in source_ids:
            if source_id not in urls:
                urls[source_id] = f"source://{source_id}"

        return urls

    async def health_check(self) -> bool:
        """Check if PostgreSQL connection is healthy."""
        try:
            pool = await self._ensure_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _row_to_crawled_page(self, row: dict[str, Any]) -> CrawledPage:
        """Convert database row to CrawledPage model."""
        return CrawledPage(
            id=str(row.get("id")) if row.get("id") is not None else None,
            source_id=row.get("source_id", ""),
            page_id=str(row.get("page_id")) if row.get("page_id") is not None else None,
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
            id=str(row.get("id")) if row.get("id") is not None else None,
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
