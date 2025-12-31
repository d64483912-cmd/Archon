"""
PostgreSQL implementation of IMigrationRepository.
"""

from typing import Any

import asyncpg

from ...domain.interfaces.migration_repository import IMigrationRepository


class PostgresMigrationRepository(IMigrationRepository):
    """PostgreSQL-based migration repository."""

    TABLE = "archon_migrations"

    def __init__(self, pool: asyncpg.Pool | None = None):
        """Initialize with optional connection pool."""
        self._pool = pool

    async def _ensure_pool(self) -> asyncpg.Pool:
        """Ensure connection pool is initialized."""
        if self._pool is None:
            from src.core.infrastructure.postgres.connection import get_postgres_pool
            self._pool = await get_postgres_pool()
        return self._pool

    async def table_exists(self) -> bool:
        """Check if the archon_migrations table exists."""
        try:
            pool = await self._ensure_pool()

            query = """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = 'archon_migrations'
                ) as exists
            """

            async with pool.acquire() as conn:
                row = await conn.fetchrow(query)

            return row["exists"] if row else False

        except Exception:
            return False

    async def get_applied_migrations(self) -> list[dict[str, Any]]:
        """Get list of applied migrations."""
        try:
            # Check if table exists first
            if not await self.table_exists():
                return []

            pool = await self._ensure_pool()

            query = f"SELECT * FROM {self.TABLE} ORDER BY applied_at DESC"

            async with pool.acquire() as conn:
                rows = await conn.fetch(query)

            return [dict(row) for row in rows]

        except Exception:
            return []

    async def health_check(self) -> bool:
        """Check if repository is healthy."""
        try:
            pool = await self._ensure_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False
