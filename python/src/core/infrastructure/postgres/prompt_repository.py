"""
PostgreSQL implementation of IPromptRepository.
"""

import asyncpg

from ...domain.interfaces.prompt_repository import IPromptRepository


class PostgresPromptRepository(IPromptRepository):
    """PostgreSQL-based prompt repository."""

    TABLE = "archon_prompts"

    def __init__(self, pool: asyncpg.Pool | None = None):
        """Initialize with optional connection pool."""
        self._pool = pool

    async def _ensure_pool(self) -> asyncpg.Pool:
        """Ensure connection pool is initialized."""
        if self._pool is None:
            from src.core.infrastructure.postgres.connection import get_postgres_pool
            self._pool = await get_postgres_pool()
        return self._pool

    async def get_all_prompts(self) -> dict[str, str]:
        """Get all prompts as a dictionary."""
        pool = await self._ensure_pool()

        query = f"SELECT prompt_name, prompt FROM {self.TABLE}"

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        return {row["prompt_name"]: row["prompt"] for row in rows}

    async def health_check(self) -> bool:
        """Check if repository is healthy."""
        try:
            pool = await self._ensure_pool()
            async with pool.acquire() as conn:
                await conn.fetchval(f"SELECT COUNT(*) FROM {self.TABLE}")
            return True
        except Exception:
            return False
