"""
ISettingsRepository - Abstract interface for settings/credentials operations.

Defines the contract for settings management operations on archon_settings.
Implementations can use Supabase, PostgreSQL, or in-memory storage.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import Setting


class ISettingsRepository(ABC):
    """
    Abstract interface for settings repository.

    Provides CRUD operations for application settings and credentials.
    Handles both plain text and encrypted values.
    """

    # =========================================================================
    # Query Operations
    # =========================================================================

    @abstractmethod
    async def get_all_settings(self) -> list[Setting]:
        """
        Get all settings.

        Returns:
            List of all Setting objects
        """
        pass

    @abstractmethod
    async def get_setting_by_key(self, key: str) -> Setting | None:
        """
        Get a setting by its unique key.

        Args:
            key: The setting key

        Returns:
            Setting if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_settings_by_category(self, category: str) -> list[Setting]:
        """
        Get all settings in a category.

        Args:
            category: The category name (e.g., "rag_strategy", "features")

        Returns:
            List of Setting objects in that category
        """
        pass

    @abstractmethod
    async def get_settings_by_keys(self, keys: list[str]) -> list[Setting]:
        """
        Get multiple settings by their keys.

        Args:
            keys: List of setting keys

        Returns:
            List of Setting objects found
        """
        pass

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    @abstractmethod
    async def upsert_setting(self, setting: Setting) -> str:
        """
        Create or update a setting.

        Uses the key as the unique identifier for conflict resolution.

        Args:
            setting: Setting object to upsert

        Returns:
            The key of the upserted setting
        """
        pass

    @abstractmethod
    async def update_setting(
        self,
        key: str,
        updates: dict[str, Any],
    ) -> Setting | None:
        """
        Update specific fields of a setting.

        Args:
            key: The setting key
            updates: Dictionary of fields to update

        Returns:
            Updated Setting if found, None otherwise
        """
        pass

    @abstractmethod
    async def delete_setting(self, key: str) -> bool:
        """
        Delete a setting by key.

        Args:
            key: The setting key to delete

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    async def delete_settings_by_category(self, category: str) -> int:
        """
        Delete all settings in a category.

        Args:
            category: The category name

        Returns:
            Number of settings deleted
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def count_settings(self, category: str | None = None) -> int:
        """
        Count settings, optionally filtered by category.

        Args:
            category: Optional category to filter

        Returns:
            Number of settings
        """
        pass

    @abstractmethod
    async def list_categories(self) -> list[str]:
        """
        List all unique categories.

        Returns:
            List of category names
        """
        pass

    # =========================================================================
    # Utility Operations
    # =========================================================================

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository connection is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
