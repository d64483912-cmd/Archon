"""
Supabase implementation of IMigrationRepository.
"""

from typing import Any

from supabase import Client

from ...domain.interfaces.migration_repository import IMigrationRepository


class SupabaseMigrationRepository(IMigrationRepository):
    """Supabase-based migration repository."""

    TABLE = "archon_migrations"

    def __init__(self, client: Client | None = None):
        """Initialize with optional Supabase client."""
        self._client = client
        self._initialized = False

    def _ensure_client(self) -> Client:
        """Get or create Supabase client."""
        if self._client is None:
            from src.server.utils import get_supabase_client
            self._client = get_supabase_client()
        return self._client

    async def table_exists(self) -> bool:
        """Check if the archon_migrations table exists."""
        try:
            client = self._ensure_client()

            # Try to query table existence via RPC
            result = client.rpc(
                "sql",
                {
                    "query": """
                        SELECT EXISTS (
                            SELECT 1
                            FROM information_schema.tables
                            WHERE table_schema = 'public'
                            AND table_name = 'archon_migrations'
                        ) as exists
                    """
                }
            ).execute()

            if result.data and len(result.data) > 0:
                return result.data[0].get("exists", False)
            return False

        except Exception:
            # If the SQL function doesn't exist or query fails, try direct query
            try:
                client = self._ensure_client()
                # Try to select from the table with limit 0
                client.table(self.TABLE).select("id").limit(0).execute()
                return True
            except Exception:
                return False

    async def get_applied_migrations(self) -> list[dict[str, Any]]:
        """Get list of applied migrations."""
        try:
            # Check if table exists first
            if not await self.table_exists():
                return []

            client = self._ensure_client()
            result = client.table(self.TABLE).select("*").order("applied_at", desc=True).execute()

            return result.data if result.data else []

        except Exception:
            return []

    async def health_check(self) -> bool:
        """Check if repository is healthy."""
        try:
            # Table may not exist yet, so just check client connection
            client = self._ensure_client()
            # Try a simple operation
            return client is not None
        except Exception:
            return False
