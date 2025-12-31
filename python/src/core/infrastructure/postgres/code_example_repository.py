"""
PostgresCodeExampleRepository - PostgreSQL/pgvector implementation of ICodeExampleRepository.

Uses asyncpg for async database access and pgvector extension for vector similarity search.
This is a native PostgreSQL alternative to the Supabase backend.
"""

import json
import logging
import os
from typing import Any

import asyncpg

from ...domain.interfaces import ICodeExampleRepository
from ...domain.models import CodeExample, CodeExampleSearchResult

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


class PostgresCodeExampleRepository(ICodeExampleRepository):
    """
    PostgreSQL implementation of code example repository.

    Uses asyncpg for async queries and pgvector for vector similarity search.
    Calls existing RPC function match_archon_code_examples_multi for vector search.

    Table:
        - archon_code_examples: Code snippets with embeddings

    Environment Variables:
        - POSTGRES_URL: Complete connection URL, OR
        - POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    """

    TABLE = "archon_code_examples"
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
                await conn.set_type_codec(
                    "vector",
                    encoder=lambda v: f"[{','.join(map(str, v))}]",
                    decoder=lambda s: [float(x) for x in s[1:-1].split(",")],
                    schema="public",
                    format="text",
                )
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
    # Search Operations
    # =========================================================================

    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[CodeExampleSearchResult]:
        """Perform vector similarity search using RPC function."""
        try:
            pool = await self._ensure_pool()
            dimension = len(embedding)

            query = """
                SELECT * FROM match_archon_code_examples_multi(
                    $1::vector, $2, $3, $4::jsonb, $5
                )
            """

            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    query,
                    embedding,
                    dimension,
                    match_count,
                    metadata_filter or {},
                    source_filter,
                )

            results = []
            for row in rows:
                similarity = float(row["similarity"])
                if similarity < self.SIMILARITY_THRESHOLD:
                    continue
                results.append(CodeExampleSearchResult.from_postgres_row(dict(row), similarity))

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
            pool = await self._ensure_pool()
            dimension = len(embedding)

            query = """
                SELECT * FROM hybrid_search_archon_code_examples_multi(
                    $1::vector, $2, $3, $4, $5::jsonb, $6
                )
            """

            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    query,
                    embedding,
                    dimension,
                    query_text,
                    match_count,
                    metadata_filter or {},
                    source_filter,
                )

            results = []
            for row in rows:
                similarity = float(row["similarity"])
                if similarity < self.SIMILARITY_THRESHOLD:
                    continue
                results.append(CodeExampleSearchResult.from_postgres_row(dict(row), similarity))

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
        pool = await self._ensure_pool()
        data = code_example.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return row["id"]

        raise RuntimeError(
            f"Failed to insert code example - no ID returned (url={code_example.url})"
        )

    async def insert_batch(
        self,
        code_examples: list[CodeExample],
        embedding_column: str | None = None,
    ) -> int:
        """Insert multiple code examples in a batch."""
        if not code_examples:
            return 0

        count = 0
        for example in code_examples:
            try:
                await self.insert(example)
                count += 1
            except Exception as e:
                logger.error("Failed to insert code example: %s", e)

        return count

    async def get_by_id(self, code_example_id: int) -> CodeExample | None:
        """Get a code example by ID."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE id = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, code_example_id)

        if not row:
            return None

        return CodeExample.from_db_row(dict(row))

    async def get_by_url(self, url: str) -> list[CodeExample]:
        """Get all code examples for a URL."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE url = $1
            ORDER BY chunk_number
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, url)

        return [CodeExample.from_db_row(dict(row)) for row in rows]

    async def get_by_source(self, source_id: str) -> list[CodeExample]:
        """Get all code examples for a source."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE source_id = $1
            ORDER BY chunk_number
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_id)

        return [CodeExample.from_db_row(dict(row)) for row in rows]

    # =========================================================================
    # Delete Operations
    # =========================================================================

    async def delete_by_url(self, urls: list[str]) -> int:
        """Delete code examples by URL."""
        if not urls:
            return 0

        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE url = ANY($1)
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, urls)

        return len(rows)

    async def delete_by_source(self, source_id: str) -> int:
        """Delete all code examples for a source."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE source_id = $1
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, source_id)

        return len(rows)

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count(self, source_id: str | None = None) -> int:
        """Count code examples, optionally filtered by source."""
        pool = await self._ensure_pool()

        if source_id:
            query = f"SELECT COUNT(*) FROM {self.TABLE} WHERE source_id = $1"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, source_id)
        else:
            query = f"SELECT COUNT(*) FROM {self.TABLE}"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query)

        return count or 0

    async def list_paginated(
        self,
        source_id: str,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple[list["CodeExample"], int]:
        """List code examples with pagination."""
        from ...domain.models.code_example import CodeExample

        pool = await self._ensure_pool()

        # Get total count
        count_query = f"SELECT COUNT(*) FROM {self.TABLE_NAME} WHERE source_id = $1"
        async with pool.acquire() as conn:
            total = await conn.fetchval(count_query, source_id) or 0

        # Get paginated results
        offset = (page - 1) * per_page
        data_query = f"""
            SELECT id, source_id, url, chunk_number, content, summary, metadata
            FROM {self.TABLE_NAME}
            WHERE source_id = $1
            ORDER BY id ASC
            LIMIT $2 OFFSET $3
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(data_query, source_id, per_page, offset)

        examples = []
        for row in rows:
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
        pool = await self._ensure_pool()

        query = f"""
            SELECT DISTINCT metadata->>'language' as language
            FROM {self.TABLE}
            WHERE metadata->>'language' IS NOT NULL
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        return [row["language"] for row in rows if row["language"]]

    async def get_statistics(self, source_id: str) -> dict[str, Any]:
        """Get statistics for code examples in a source."""
        pool = await self._ensure_pool()

        count_query = f"SELECT COUNT(*) FROM {self.TABLE} WHERE source_id = $1"
        languages_query = f"""
            SELECT DISTINCT metadata->>'language' as language
            FROM {self.TABLE}
            WHERE source_id = $1 AND metadata->>'language' IS NOT NULL
        """

        async with pool.acquire() as conn:
            count = await conn.fetchval(count_query, source_id) or 0
            lang_rows = await conn.fetch(languages_query, source_id)

        languages = [row["language"] for row in lang_rows if row["language"]]

        return {
            "source_id": source_id,
            "count": count,
            "languages": languages,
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
