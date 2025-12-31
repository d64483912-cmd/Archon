"""
PostgresSettingsRepository - PostgreSQL implementation of ISettingsRepository.

Uses asyncpg for async database access. This is the native PostgreSQL
alternative to the Supabase backend for archon_settings table.
"""

import json
import logging
import os
from typing import Any

import asyncpg

from ...domain.interfaces import ISettingsRepository
from ...domain.models import Setting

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


class PostgresSettingsRepository(ISettingsRepository):
    """
    PostgreSQL implementation of settings repository.

    Uses asyncpg for async queries against archon_settings table.

    Environment Variables:
        - POSTGRES_URL: Complete connection URL, OR
        - POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    """

    TABLE = "archon_settings"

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

    async def get_all_settings(self) -> list[Setting]:
        """Get all settings."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            ORDER BY key ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        return [Setting.from_db_row(dict(row)) for row in rows]

    async def get_setting_by_key(self, key: str) -> Setting | None:
        """Get a setting by its unique key."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE key = $1
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, key)

        if not row:
            return None

        return Setting.from_db_row(dict(row))

    async def get_settings_by_category(self, category: str) -> list[Setting]:
        """Get all settings in a category."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE category = $1
            ORDER BY key ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, category)

        return [Setting.from_db_row(dict(row)) for row in rows]

    async def get_settings_by_keys(self, keys: list[str]) -> list[Setting]:
        """Get multiple settings by their keys."""
        if not keys:
            return []

        pool = await self._ensure_pool()

        query = f"""
            SELECT * FROM {self.TABLE}
            WHERE key = ANY($1)
            ORDER BY key ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, keys)

        return [Setting.from_db_row(dict(row)) for row in rows]

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def upsert_setting(self, setting: Setting) -> str:
        """Create or update a setting."""
        pool = await self._ensure_pool()
        data = setting.to_upsert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        # Build upsert with ON CONFLICT on key
        update_cols = [f"{col} = EXCLUDED.{col}" for col in columns if col != "key"]

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            ON CONFLICT (key) DO UPDATE SET {', '.join(update_cols)}, updated_at = NOW()
            RETURNING key
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if row:
            return row["key"]

        raise RuntimeError(f"Failed to upsert setting - no key returned (key={setting.key})")

    async def update_setting(
        self,
        key: str,
        updates: dict[str, Any],
    ) -> Setting | None:
        """Update specific fields of a setting."""
        if not updates:
            return await self.get_setting_by_key(key)

        pool = await self._ensure_pool()

        # Build SET clause
        set_parts = []
        values = []
        for i, (field, value) in enumerate(updates.items()):
            set_parts.append(f"{field} = ${i + 1}")
            values.append(value)

        values.append(key)

        query = f"""
            UPDATE {self.TABLE}
            SET {', '.join(set_parts)}, updated_at = NOW()
            WHERE key = ${len(values)}
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            return None

        return Setting.from_db_row(dict(row))

    async def delete_setting(self, key: str) -> bool:
        """Delete a setting by key."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE key = $1
            RETURNING key
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, key)

        return row is not None

    async def delete_settings_by_category(self, category: str) -> int:
        """Delete all settings in a category."""
        pool = await self._ensure_pool()

        query = f"""
            DELETE FROM {self.TABLE}
            WHERE category = $1
        """

        async with pool.acquire() as conn:
            result = await conn.execute(query, category)

        # Parse the result to get count (e.g., "DELETE 5")
        count = int(result.split()[-1]) if result else 0
        return count

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_settings(self, category: str | None = None) -> int:
        """Count settings, optionally filtered by category."""
        pool = await self._ensure_pool()

        if category:
            query = f"""
                SELECT COUNT(*) FROM {self.TABLE}
                WHERE category = $1
            """
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, category)
        else:
            query = f"SELECT COUNT(*) FROM {self.TABLE}"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query)

        return count or 0

    async def list_categories(self) -> list[str]:
        """List all unique categories."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT DISTINCT category FROM {self.TABLE}
            WHERE category IS NOT NULL
            ORDER BY category ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        return [row["category"] for row in rows]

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
