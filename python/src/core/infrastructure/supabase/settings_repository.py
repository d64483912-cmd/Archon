"""
SupabaseSettingsRepository - Supabase implementation of ISettingsRepository.

Uses the Supabase Python client for CRUD operations on archon_settings table.
This is the current production backend for Archon.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import ISettingsRepository
from ...domain.models import Setting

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


class SupabaseSettingsRepository(ISettingsRepository):
    """
    Supabase implementation of settings repository.

    Uses Supabase client for CRUD operations on archon_settings.

    Table:
        - archon_settings: Application settings and credentials
    """

    TABLE = "archon_settings"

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
    # Query Operations
    # =========================================================================

    async def get_all_settings(self) -> list[Setting]:
        """Get all settings."""
        response = self._client.table(self.TABLE).select("*").order("key").execute()

        results = []
        if response.data:
            for row in response.data:
                results.append(Setting.from_db_row(row))

        return results

    async def get_setting_by_key(self, key: str) -> Setting | None:
        """Get a setting by its unique key."""
        response = self._client.table(self.TABLE).select("*").eq("key", key).single().execute()

        if not response.data:
            return None

        return Setting.from_db_row(response.data)

    async def get_settings_by_category(self, category: str) -> list[Setting]:
        """Get all settings in a category."""
        response = (
            self._client.table(self.TABLE).select("*").eq("category", category).order("key").execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(Setting.from_db_row(row))

        return results

    async def get_settings_by_keys(self, keys: list[str]) -> list[Setting]:
        """Get multiple settings by their keys."""
        if not keys:
            return []

        response = (
            self._client.table(self.TABLE).select("*").in_("key", keys).order("key").execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(Setting.from_db_row(row))

        return results

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def upsert_setting(self, setting: Setting) -> str:
        """Create or update a setting."""
        data = setting.to_upsert_dict()

        response = self._client.table(self.TABLE).upsert(data, on_conflict="key").execute()

        if response.data and len(response.data) > 0:
            return response.data[0].get("key", "")

        raise RuntimeError(f"Failed to upsert setting - no key returned (key={setting.key})")

    async def update_setting(
        self,
        key: str,
        updates: dict[str, Any],
    ) -> Setting | None:
        """Update specific fields of a setting."""
        if not updates:
            return await self.get_setting_by_key(key)

        response = self._client.table(self.TABLE).update(updates).eq("key", key).execute()

        if not response.data or len(response.data) == 0:
            return None

        return Setting.from_db_row(response.data[0])

    async def delete_setting(self, key: str) -> bool:
        """Delete a setting by key."""
        response = self._client.table(self.TABLE).delete().eq("key", key).execute()

        return response.data is not None and len(response.data) > 0

    async def delete_settings_by_category(self, category: str) -> int:
        """Delete all settings in a category."""
        response = self._client.table(self.TABLE).delete().eq("category", category).execute()

        return len(response.data) if response.data else 0

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_settings(self, category: str | None = None) -> int:
        """Count settings, optionally filtered by category."""
        query = self._client.table(self.TABLE).select("*", count="exact")

        if category:
            query = query.eq("category", category)

        response = query.execute()
        return response.count or 0

    async def list_categories(self) -> list[str]:
        """List all unique categories."""
        # Supabase doesn't have a direct DISTINCT, so we fetch and deduplicate
        response = self._client.table(self.TABLE).select("category").not_.is_("category", "null").execute()

        categories = set()
        if response.data:
            for row in response.data:
                if row.get("category"):
                    categories.add(row["category"])

        return sorted(list(categories))

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def health_check(self) -> bool:
        """Check if Supabase connection is healthy."""
        try:
            self._client.table(self.TABLE).select("key").limit(1).execute()
            return True
        except Exception:
            return False
