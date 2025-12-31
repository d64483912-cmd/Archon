"""
PostgreSQL implementation of IProjectSourceRepository.

Uses asyncpg for async PostgreSQL operations.
"""

import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

import asyncpg

from ...domain.interfaces.project_source_repository import IProjectSourceRepository
from ...domain.models.project_source import ProjectSource


def _get_connection_string() -> str:
    """Build PostgreSQL connection string from environment variables."""
    postgres_url = os.getenv("POSTGRES_URL")
    if postgres_url:
        return postgres_url

    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    database = os.getenv("POSTGRES_DB", "postgres")
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")

    if not user:
        raise ValueError(
            "PostgreSQL credentials not configured. "
            "Set POSTGRES_URL or POSTGRES_HOST/USER/PASSWORD environment variables."
        )

    return f"postgresql://{user}:{password}@{host}:{port}/{database}"


class PostgresProjectSourceRepository(IProjectSourceRepository):
    """PostgreSQL implementation using asyncpg."""

    def __init__(self, pool: asyncpg.Pool | None = None):
        """Initialize with optional connection pool."""
        self._pool = pool
        self._connection_string = _get_connection_string()

    async def _get_pool(self) -> asyncpg.Pool:
        """Get or create connection pool."""
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                self._connection_string,
                min_size=1,
                max_size=10,
            )
        return self._pool

    @asynccontextmanager
    async def _get_connection(self):
        """Get a connection from the pool."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            yield conn

    def _row_to_model(self, row: dict[str, Any]) -> ProjectSource:
        """Convert database row to ProjectSource model."""
        return ProjectSource(
            id=str(row.get("id", "")),
            project_id=str(row.get("project_id", "")),
            source_id=str(row.get("source_id", "")),
            notes=row.get("notes"),
            created_at=row.get("created_at"),
        )

    async def get_sources_for_project(self, project_id: str) -> list[ProjectSource]:
        """Get all source links for a project."""
        async with self._get_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT id, project_id, source_id, notes, created_at
                FROM archon_project_sources
                WHERE project_id = $1
                ORDER BY created_at DESC
                """,
                project_id,
            )
            return [self._row_to_model(dict(row)) for row in rows]

    async def get_sources_by_type(
        self, project_id: str, source_type: str
    ) -> list[str]:
        """Get source IDs for a project filtered by type."""
        async with self._get_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT source_id
                FROM archon_project_sources
                WHERE project_id = $1 AND notes = $2
                """,
                project_id,
                source_type,
            )
            return [str(row["source_id"]) for row in rows]

    async def link_source(
        self, project_id: str, source_id: str, notes: str | None = None
    ) -> str | None:
        """Create a link between a project and a source."""
        async with self._get_connection() as conn:
            link_id = str(uuid.uuid4())
            try:
                await conn.execute(
                    """
                    INSERT INTO archon_project_sources (id, project_id, source_id, notes, created_at)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (project_id, source_id) DO UPDATE SET notes = $4
                    """,
                    link_id,
                    project_id,
                    source_id,
                    notes,
                    datetime.utcnow(),
                )
                return link_id
            except Exception:
                return None

    async def unlink_source(self, project_id: str, source_id: str) -> bool:
        """Remove a link between a project and a source."""
        async with self._get_connection() as conn:
            result = await conn.execute(
                """
                DELETE FROM archon_project_sources
                WHERE project_id = $1 AND source_id = $2
                """,
                project_id,
                source_id,
            )
            # asyncpg returns "DELETE N" where N is count
            return "DELETE 0" not in result

    async def unlink_sources_by_type(self, project_id: str, source_type: str) -> int:
        """Remove all source links of a specific type for a project."""
        async with self._get_connection() as conn:
            result = await conn.execute(
                """
                DELETE FROM archon_project_sources
                WHERE project_id = $1 AND notes = $2
                """,
                project_id,
                source_type,
            )
            # Parse "DELETE N" to get count
            try:
                return int(result.split()[-1])
            except (ValueError, IndexError):
                return 0

    async def replace_sources_by_type(
        self, project_id: str, source_type: str, source_ids: list[str]
    ) -> tuple[int, int]:
        """Replace all sources of a type with new ones."""
        # First delete existing
        await self.unlink_sources_by_type(project_id, source_type)

        # Then add new ones
        success_count = 0
        failed_count = 0

        for source_id in source_ids:
            result = await self.link_source(project_id, source_id, source_type)
            if result:
                success_count += 1
            else:
                failed_count += 1

        return success_count, failed_count

    async def get_projects_for_source(self, source_id: str) -> list[str]:
        """Get all project IDs that link to a source."""
        async with self._get_connection() as conn:
            rows = await conn.fetch(
                """
                SELECT DISTINCT project_id
                FROM archon_project_sources
                WHERE source_id = $1
                """,
                source_id,
            )
            return [str(row["project_id"]) for row in rows]

    async def count_links(self, project_id: str | None = None) -> int:
        """Count project-source links."""
        async with self._get_connection() as conn:
            if project_id:
                result = await conn.fetchval(
                    """
                    SELECT COUNT(*) FROM archon_project_sources
                    WHERE project_id = $1
                    """,
                    project_id,
                )
            else:
                result = await conn.fetchval(
                    "SELECT COUNT(*) FROM archon_project_sources"
                )
            return result or 0

    async def health_check(self) -> bool:
        """Check if the repository connection is healthy."""
        try:
            async with self._get_connection() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False
