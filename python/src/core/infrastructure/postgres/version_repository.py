"""
PostgresVersionRepository - PostgreSQL implementation of IVersionRepository.

Uses asyncpg for async database access. This is the native PostgreSQL
alternative to the Supabase backend for archon_document_versions table.
"""

import json
import logging
import os
from typing import Any

import asyncpg

from ...domain.interfaces import IVersionRepository
from ...domain.models import DocumentVersion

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


class PostgresVersionRepository(IVersionRepository):
    """
    PostgreSQL implementation of version repository.

    Uses asyncpg for async queries against archon_document_versions table.

    Environment Variables:
        - POSTGRES_URL: Complete connection URL, OR
        - POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    """

    TABLE = "archon_document_versions"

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

    async def get_versions(
        self,
        project_id: str,
        field_name: str | None = None,
        limit: int | None = None,
    ) -> list[DocumentVersion]:
        """Get version history for a project, optionally filtered by field."""
        pool = await self._ensure_pool()

        conditions = ["project_id = $1"]
        params: list[Any] = [project_id]
        param_idx = 2

        if field_name:
            conditions.append(f"field_name = ${param_idx}")
            params.append(field_name)
            param_idx += 1

        where_clause = " AND ".join(conditions)

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE {where_clause}
            ORDER BY version_number DESC
        """

        if limit:
            query += f" LIMIT {limit}"

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [DocumentVersion.from_db_row(dict(row)) for row in rows]

    async def get_version(
        self,
        project_id: str,
        field_name: str,
        version_number: int,
    ) -> DocumentVersion | None:
        """Get a specific version by project, field, and version number."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE project_id = $1 AND field_name = $2 AND version_number = $3
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id, field_name, version_number)

        if not row:
            return None

        return DocumentVersion.from_db_row(dict(row))

    async def get_latest_version(
        self,
        project_id: str,
        field_name: str,
    ) -> DocumentVersion | None:
        """Get the latest version for a project field."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE project_id = $1 AND field_name = $2
            ORDER BY version_number DESC
            LIMIT 1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id, field_name)

        if not row:
            return None

        return DocumentVersion.from_db_row(dict(row))

    async def get_version_by_id(self, version_id: str) -> DocumentVersion | None:
        """Get a version by its unique ID."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE id = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, version_id)

        if not row:
            return None

        return DocumentVersion.from_db_row(dict(row))

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def create_version(self, version: DocumentVersion) -> str:
        """
        Create a new version record.

        Automatically determines the next version number for the project/field.
        """
        pool = await self._ensure_pool()

        # Get next version number
        next_version = await self.get_next_version_number(
            version.project_id, version.field_name
        )

        # Update version object with the next version number
        data = version.to_insert_dict()
        data["version_number"] = next_version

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
            return str(row["id"])

        raise RuntimeError(
            f"Failed to create version - no ID returned (project_id={version.project_id})"
        )

    async def delete_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """Delete version history for a project."""
        pool = await self._ensure_pool()

        if field_name:
            query = f"""
                DELETE FROM {self.TABLE}
                WHERE project_id = $1 AND field_name = $2
            """
            async with pool.acquire() as conn:
                result = await conn.execute(query, project_id, field_name)
        else:
            query = f"""
                DELETE FROM {self.TABLE}
                WHERE project_id = $1
            """
            async with pool.acquire() as conn:
                result = await conn.execute(query, project_id)

        # Parse the result to get count (e.g., "DELETE 5")
        count = int(result.split()[-1]) if result else 0
        return count

    async def delete_version(self, version_id: str) -> bool:
        """Delete a specific version."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE id = $1
            RETURNING id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, version_id)

        return row is not None

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """Count versions for a project."""
        pool = await self._ensure_pool()

        if field_name:
            query = f"""
                SELECT COUNT(*) FROM {self.TABLE}
                WHERE project_id = $1 AND field_name = $2
            """
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, project_id, field_name)
        else:
            query = f"""
                SELECT COUNT(*) FROM {self.TABLE}
                WHERE project_id = $1
            """
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, project_id)

        return count or 0

    async def get_next_version_number(
        self,
        project_id: str,
        field_name: str,
    ) -> int:
        """Get the next version number for a project field."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT MAX(version_number) FROM {self.TABLE}
            WHERE project_id = $1 AND field_name = $2
        """

        async with pool.acquire() as conn:
            max_version = await conn.fetchval(query, project_id, field_name)

        return (max_version or 0) + 1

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
