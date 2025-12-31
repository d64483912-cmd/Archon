"""
SupabaseVersionRepository - Supabase implementation of IVersionRepository.

Uses the Supabase Python client for CRUD operations on archon_document_versions table.
This is the current production backend for Archon.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import IVersionRepository
from ...domain.models import DocumentVersion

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


class SupabaseVersionRepository(IVersionRepository):
    """
    Supabase implementation of version repository.

    Uses Supabase client for CRUD operations on archon_document_versions.

    Table:
        - archon_document_versions: Version history for project JSONB fields
    """

    TABLE = "archon_document_versions"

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

    async def get_versions(
        self,
        project_id: str,
        field_name: str | None = None,
        limit: int | None = None,
    ) -> list[DocumentVersion]:
        """Get version history for a project, optionally filtered by field."""
        query = self._client.table(self.TABLE).select("*").eq("project_id", project_id)

        if field_name:
            query = query.eq("field_name", field_name)

        query = query.order("version_number", desc=True)

        if limit:
            query = query.limit(limit)

        response = query.execute()

        results = []
        if response.data:
            for row in response.data:
                results.append(DocumentVersion.from_db_row(row))

        return results

    async def get_version(
        self,
        project_id: str,
        field_name: str,
        version_number: int,
    ) -> DocumentVersion | None:
        """Get a specific version by project, field, and version number."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("project_id", project_id)
            .eq("field_name", field_name)
            .eq("version_number", version_number)
            .single()
            .execute()
        )

        if not response.data:
            return None

        return DocumentVersion.from_db_row(response.data)

    async def get_latest_version(
        self,
        project_id: str,
        field_name: str,
    ) -> DocumentVersion | None:
        """Get the latest version for a project field."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("project_id", project_id)
            .eq("field_name", field_name)
            .order("version_number", desc=True)
            .limit(1)
            .execute()
        )

        if not response.data or len(response.data) == 0:
            return None

        return DocumentVersion.from_db_row(response.data[0])

    async def get_version_by_id(self, version_id: str) -> DocumentVersion | None:
        """Get a version by its unique ID."""
        response = self._client.table(self.TABLE).select("*").eq("id", version_id).single().execute()

        if not response.data:
            return None

        return DocumentVersion.from_db_row(response.data)

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    async def create_version(self, version: DocumentVersion) -> str:
        """
        Create a new version record.

        Automatically determines the next version number for the project/field.
        """
        # Get next version number
        next_version = await self.get_next_version_number(version.project_id, version.field_name)

        # Prepare data with the next version number
        data = version.to_insert_dict()
        data["version_number"] = next_version

        response = self._client.table(self.TABLE).insert(data).execute()

        if response.data and len(response.data) > 0:
            return str(response.data[0].get("id", ""))

        raise RuntimeError(
            f"Failed to create version - no ID returned (project_id={version.project_id})"
        )

    async def delete_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """Delete version history for a project."""
        query = self._client.table(self.TABLE).delete().eq("project_id", project_id)

        if field_name:
            query = query.eq("field_name", field_name)

        response = query.execute()

        return len(response.data) if response.data else 0

    async def delete_version(self, version_id: str) -> bool:
        """Delete a specific version."""
        response = self._client.table(self.TABLE).delete().eq("id", version_id).execute()

        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def count_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """Count versions for a project."""
        query = self._client.table(self.TABLE).select("*", count="exact").eq("project_id", project_id)

        if field_name:
            query = query.eq("field_name", field_name)

        response = query.execute()
        return response.count or 0

    async def get_next_version_number(
        self,
        project_id: str,
        field_name: str,
    ) -> int:
        """Get the next version number for a project field."""
        response = (
            self._client.table(self.TABLE)
            .select("version_number")
            .eq("project_id", project_id)
            .eq("field_name", field_name)
            .order("version_number", desc=True)
            .limit(1)
            .execute()
        )

        if response.data and len(response.data) > 0:
            return response.data[0]["version_number"] + 1

        return 1

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def health_check(self) -> bool:
        """Check if Supabase connection is healthy."""
        try:
            self._client.table(self.TABLE).select("id").limit(1).execute()
            return True
        except Exception:
            return False
