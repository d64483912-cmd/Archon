"""
PostgresSourceRepository - PostgreSQL implementation of ISourceRepository.

Uses asyncpg for async database access. This is the native PostgreSQL
alternative to the Supabase backend for archon_sources table.
"""

import json
import logging
import os
from typing import Any

import asyncpg

from ...domain.interfaces import ISourceRepository
from ...domain.models import Source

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


class PostgresSourceRepository(ISourceRepository):
    """
    PostgreSQL implementation of source repository.

    Uses asyncpg for async queries against archon_sources table.

    Environment Variables:
        - POSTGRES_URL: Complete connection URL, OR
        - POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    """

    TABLE = "archon_sources"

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

        Creates pool on first use and registers JSONB codec.

        Returns:
            asyncpg connection pool
        """
        if self._pool is None:

            async def init_connection(conn):
                """Initialize each connection with type codecs."""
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
    # Query Operations
    # =========================================================================

    async def get_all_sources(self) -> list[Source]:
        """Get all knowledge sources."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            ORDER BY created_at DESC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        return [Source.from_db_row(dict(row)) for row in rows]

    async def get_source_by_id(self, source_id: str) -> Source | None:
        """Get a source by its ID."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE source_id = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, source_id)

        if not row:
            return None

        return Source.from_db_row(dict(row))

    async def get_sources_by_ids(self, source_ids: list[str]) -> list[Source]:
        """Get multiple sources by their IDs."""
        if not source_ids:
            return []

        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE source_id = ANY($1)
            ORDER BY created_at DESC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_ids)

        return [Source.from_db_row(dict(row)) for row in rows]

    async def get_source_by_url(self, url: str) -> Source | None:
        """Get a source by its URL."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE source_url = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, url)

        if not row:
            return None

        return Source.from_db_row(dict(row))

    async def search_sources(
        self,
        query: str | None = None,
        knowledge_type: str | None = None,
    ) -> list[Source]:
        """Search sources by text query or knowledge type."""
        pool = await self._ensure_pool()

        conditions = []
        params = []
        param_idx = 1

        if query:
            conditions.append(f"""
                (title ILIKE ${param_idx}
                 OR summary ILIKE ${param_idx}
                 OR source_display_name ILIKE ${param_idx})
            """)
            params.append(f"%{query}%")
            param_idx += 1

        if knowledge_type:
            conditions.append(f"metadata->>'knowledge_type' = ${param_idx}")
            params.append(knowledge_type)
            param_idx += 1

        where_clause = " AND ".join(conditions) if conditions else "TRUE"

        sql = f"""
            SELECT * FROM {self.TABLE}
            WHERE {where_clause}
            ORDER BY created_at DESC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

        return [Source.from_db_row(dict(row)) for row in rows]

    async def list_sources_paginated(
        self,
        page: int = 1,
        per_page: int = 20,
        knowledge_type: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Source], int]:
        """List sources with pagination and optional filters."""
        pool = await self._ensure_pool()

        conditions = []
        params = []
        param_idx = 1

        if knowledge_type:
            conditions.append(f"metadata->>'knowledge_type' = ${param_idx}")
            params.append(knowledge_type)
            param_idx += 1

        if search:
            conditions.append(f"(title ILIKE ${param_idx} OR summary ILIKE ${param_idx})")
            params.append(f"%{search}%")
            param_idx += 1

        where_clause = " AND ".join(conditions) if conditions else "TRUE"

        # Get count
        count_sql = f"""
            SELECT COUNT(*) as total FROM {self.TABLE}
            WHERE {where_clause}
        """

        # Get paginated data
        offset = (page - 1) * per_page
        data_sql = f"""
            SELECT source_id, title, summary, metadata, source_url, created_at, updated_at
            FROM {self.TABLE}
            WHERE {where_clause}
            ORDER BY updated_at DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        data_params = params + [per_page, offset]

        async with pool.acquire() as conn:
            count_row = await conn.fetchrow(count_sql, *params)
            total = count_row["total"] if count_row else 0

            rows = await conn.fetch(data_sql, *data_params)

        sources = [Source.from_db_row(dict(row)) for row in rows]
        return sources, total

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def create_source(self, source: Source) -> str:
        """Create a new source."""
        pool = await self._ensure_pool()
        data = source.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING source_id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return row["source_id"]

        raise RuntimeError(f"Failed to create source - no ID returned (source_id={source.source_id})")

    async def upsert_source(self, source: Source) -> str:
        """Create or update a source."""
        pool = await self._ensure_pool()
        data = source.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        # Build upsert with ON CONFLICT
        update_cols = [f"{col} = EXCLUDED.{col}" for col in columns if col != "source_id"]

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            ON CONFLICT (source_id) DO UPDATE SET {', '.join(update_cols)}
            RETURNING source_id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return row["source_id"]

        raise RuntimeError(f"Failed to upsert source - no ID returned (source_id={source.source_id})")

    async def update_source(
        self,
        source_id: str,
        updates: dict[str, Any],
    ) -> Source | None:
        """Update specific fields of a source."""
        if not updates:
            return await self.get_source_by_id(source_id)

        pool = await self._ensure_pool()

        # Build SET clause
        set_parts = []
        values = []
        for i, (key, value) in enumerate(updates.items()):
            set_parts.append(f"{key} = ${i + 1}")
            values.append(value)

        values.append(source_id)

        query = f"""
            UPDATE {self.TABLE}
            SET {', '.join(set_parts)}, updated_at = NOW()
            WHERE source_id = ${len(values)}
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            return None

        return Source.from_db_row(dict(row))

    async def delete_source(self, source_id: str) -> bool:
        """Delete a source by ID."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE source_id = $1
            RETURNING source_id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, source_id)

        return row is not None

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_sources(self, knowledge_type: str | None = None) -> int:
        """Count sources, optionally filtered by knowledge type."""
        pool = await self._ensure_pool()

        if knowledge_type:
            query = f"""
                SELECT COUNT(*) FROM {self.TABLE}
                WHERE metadata->>'knowledge_type' = $1
            """
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, knowledge_type)
        else:
            query = f"SELECT COUNT(*) FROM {self.TABLE}"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query)

        return count or 0

    async def get_source_statistics(self, source_id: str) -> dict[str, Any]:
        """Get statistics for a source."""
        pool = await self._ensure_pool()

        # Get source details
        source = await self.get_source_by_id(source_id)
        if not source:
            return {}

        # Get page count
        page_query = """
            SELECT COUNT(*) FROM archon_page_metadata
            WHERE source_id = $1
        """

        # Get chunk count
        chunk_query = """
            SELECT COUNT(*) FROM archon_crawled_pages
            WHERE source_id = $1
        """

        async with pool.acquire() as conn:
            page_count = await conn.fetchval(page_query, source_id) or 0
            chunk_count = await conn.fetchval(chunk_query, source_id) or 0

        return {
            "source_id": source_id,
            "total_word_count": source.total_word_count,
            "page_count": page_count,
            "chunk_count": chunk_count,
            "metadata": source.metadata,
        }

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def health_check(self) -> bool:
        """Check if PostgreSQL connection is healthy."""
        try:
            pool = await self._ensure_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False
