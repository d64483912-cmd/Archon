"""
IMigrationRepository interface - Abstract contract for migration tracking.

This interface defines operations for tracking database migrations.
"""

from abc import ABC, abstractmethod
from typing import Any


class IMigrationRepository(ABC):
    """
    Abstract repository for migration tracking operations.

    Implementations:
        - SupabaseMigrationRepository: Uses Supabase client
        - PostgresMigrationRepository: Uses asyncpg
    """

    @abstractmethod
    async def table_exists(self) -> bool:
        """
        Check if the archon_migrations table exists.

        Returns:
            True if table exists, False otherwise
        """
        pass

    @abstractmethod
    async def get_applied_migrations(self) -> list[dict[str, Any]]:
        """
        Get list of applied migrations.

        Returns:
            List of migration records (id, version, migration_name, applied_at, checksum)
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
