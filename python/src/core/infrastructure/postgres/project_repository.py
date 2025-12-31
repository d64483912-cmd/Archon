"""
PostgresProjectRepository - PostgreSQL implementation of IProjectRepository.

Uses asyncpg for async database access.
"""

import json
import logging
import os
from datetime import datetime
from typing import Any

import asyncpg

from ...domain.interfaces import IProjectRepository
from ...domain.models import Project, ProjectStats

logger = logging.getLogger(__name__)


def _get_connection_string() -> str:
    """Build PostgreSQL connection string from environment."""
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


class PostgresProjectRepository(IProjectRepository):
    """
    PostgreSQL implementation of project repository.

    Table: archon_projects
    """

    TABLE = "archon_projects"

    def __init__(self, pool: asyncpg.Pool | None = None):
        """Initialize repository with optional connection pool."""
        self._pool = pool
        self._connection_string = _get_connection_string() if pool is None else None
        self._initialized = pool is not None

    async def _ensure_pool(self) -> asyncpg.Pool:
        """Ensure connection pool is initialized."""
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
    # CRUD Operations
    # =========================================================================

    async def create(self, project: Project) -> Project:
        """Create a new project."""
        pool = await self._ensure_pool()
        data = project.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            raise RuntimeError("Failed to create project - no data returned")

        return self._row_to_project(dict(row))

    async def get_by_id(self, project_id: str) -> Project | None:
        """Get a project by ID."""
        pool = await self._ensure_pool()

        query = f"SELECT * FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id)

        if not row:
            return None

        return self._row_to_project(dict(row))

    async def get_all(self, include_content: bool = True) -> list[Project]:
        """Get all projects ordered by created_at descending."""
        pool = await self._ensure_pool()

        query = f"SELECT * FROM {self.TABLE} ORDER BY created_at DESC"

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        projects = []
        for row in rows:
            project = self._row_to_project(dict(row))
            if not include_content:
                # Clear large fields for lightweight response
                project.docs = []
                project.features = []
                project.data = []
            projects.append(project)

        return projects

    async def update(self, project_id: str, updates: dict[str, Any]) -> Project | None:
        """Update a project."""
        pool = await self._ensure_pool()

        # Filter allowed fields
        allowed_fields = [
            "title", "description", "github_repo", "docs",
            "features", "data", "pinned", "technical_sources", "business_sources"
        ]
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields}
        filtered_updates["updated_at"] = datetime.now().isoformat()

        if not filtered_updates:
            return await self.get_by_id(project_id)

        # Build SET clause
        set_clauses = []
        values = []
        for i, (key, value) in enumerate(filtered_updates.items(), start=1):
            set_clauses.append(f"{key} = ${i}")
            values.append(value)

        values.append(project_id)

        query = f"""
            UPDATE {self.TABLE}
            SET {', '.join(set_clauses)}
            WHERE id = ${len(values)}
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            return None

        return self._row_to_project(dict(row))

    async def delete(self, project_id: str) -> bool:
        """Delete a project (cascade deletes tasks)."""
        pool = await self._ensure_pool()

        query = f"DELETE FROM {self.TABLE} WHERE id = $1 RETURNING id"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id)

        return row is not None

    # =========================================================================
    # Query Operations
    # =========================================================================

    async def search(self, query: str, limit: int = 10) -> list[Project]:
        """Search projects by title or description."""
        pool = await self._ensure_pool()

        search_pattern = f"%{query}%"
        sql = f"""
            SELECT * FROM {self.TABLE}
            WHERE title ILIKE $1 OR description ILIKE $1
            ORDER BY created_at DESC
            LIMIT $2
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, search_pattern, limit)

        return [self._row_to_project(dict(row)) for row in rows]

    async def count(self) -> int:
        """Count total projects."""
        pool = await self._ensure_pool()

        query = f"SELECT COUNT(*) FROM {self.TABLE}"

        async with pool.acquire() as conn:
            count = await conn.fetchval(query)

        return count or 0

    async def exists(self, project_id: str) -> bool:
        """Check if a project exists."""
        pool = await self._ensure_pool()

        query = f"SELECT 1 FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id)

        return row is not None

    # =========================================================================
    # Feature Operations
    # =========================================================================

    async def get_features(self, project_id: str) -> list[dict[str, Any]]:
        """Get features from a project's features field."""
        pool = await self._ensure_pool()

        query = f"SELECT features FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id)

        if not row:
            raise RuntimeError(f"Project {project_id} not found")

        features = row.get("features", [])
        if isinstance(features, list):
            return features
        return []

    async def update_features(
        self, project_id: str, features: list[dict[str, Any]]
    ) -> bool:
        """Update a project's features field."""
        pool = await self._ensure_pool()

        query = f"""
            UPDATE {self.TABLE}
            SET features = $1, updated_at = $2
            WHERE id = $3
            RETURNING id
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                query, features, datetime.now().isoformat(), project_id
            )

        return row is not None

    # =========================================================================
    # Pinning Operations
    # =========================================================================

    async def set_pinned(self, project_id: str, pinned: bool) -> bool:
        """Set a project's pinned status (only one can be pinned)."""
        pool = await self._ensure_pool()

        async with pool.acquire() as conn:
            async with conn.transaction():
                if pinned:
                    # Unpin all other projects first
                    await conn.execute(
                        f"UPDATE {self.TABLE} SET pinned = false WHERE pinned = true AND id != $1",
                        project_id
                    )

                # Update the target project
                row = await conn.fetchrow(
                    f"""
                    UPDATE {self.TABLE}
                    SET pinned = $1, updated_at = $2
                    WHERE id = $3
                    RETURNING id
                    """,
                    pinned,
                    datetime.now().isoformat(),
                    project_id
                )

        return row is not None

    async def get_pinned(self) -> Project | None:
        """Get the currently pinned project."""
        pool = await self._ensure_pool()

        query = f"SELECT * FROM {self.TABLE} WHERE pinned = true LIMIT 1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query)

        if not row:
            return None

        return self._row_to_project(dict(row))

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def get_stats(self, project_id: str) -> ProjectStats | None:
        """Get statistics for a project."""
        pool = await self._ensure_pool()

        query = f"SELECT docs, features, data FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, project_id)

        if not row:
            return None

        docs = row.get("docs", [])
        features = row.get("features", [])
        data = row.get("data", [])

        return ProjectStats(
            docs_count=len(docs) if isinstance(docs, list) else 0,
            features_count=len(features) if isinstance(features, list) else 0,
            has_data=bool(data),
        )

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

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _row_to_project(self, row: dict[str, Any]) -> Project:
        """Convert database row to Project model."""
        return Project(
            id=str(row.get("id")) if row.get("id") else None,
            title=row.get("title", ""),
            description=row.get("description"),
            github_repo=row.get("github_repo"),
            docs=row.get("docs", []),
            features=row.get("features", []),
            data=row.get("data", []),
            pinned=row.get("pinned", False),
            technical_sources=row.get("technical_sources", []),
            business_sources=row.get("business_sources", []),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )
