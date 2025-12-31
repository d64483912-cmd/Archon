"""
SupabaseProjectSourceRepository - Supabase implementation of IProjectSourceRepository.

Uses the Supabase Python client for CRUD operations on archon_project_sources table.
This table manages the many-to-many relationship between projects and knowledge sources.
"""

import logging
import os
import uuid
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces.project_source_repository import IProjectSourceRepository
from ...domain.models.project_source import ProjectSource

logger = logging.getLogger(__name__)


def _get_supabase_client() -> Client:
    """Get a Supabase client instance."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")

    if not url or not key:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set in environment variables")

    return create_client(url, key)


class SupabaseProjectSourceRepository(IProjectSourceRepository):
    """Supabase implementation of project source repository."""

    TABLE = "archon_project_sources"

    def __init__(self, client: Client | None = None):
        """Initialize repository with optional Supabase client."""
        self._client = client or _get_supabase_client()

    @property
    def client(self) -> Client:
        """Get the Supabase client."""
        return self._client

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
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("project_id", project_id)
            .order("created_at", desc=True)
            .execute()
        )

        if not response.data:
            return []

        return [self._row_to_model(row) for row in response.data]

    async def get_sources_by_type(
        self, project_id: str, source_type: str
    ) -> list[str]:
        """Get source IDs for a project filtered by type."""
        response = (
            self._client.table(self.TABLE)
            .select("source_id")
            .eq("project_id", project_id)
            .eq("notes", source_type)
            .execute()
        )

        if not response.data:
            return []

        return [str(row["source_id"]) for row in response.data]

    async def link_source(
        self, project_id: str, source_id: str, notes: str | None = None
    ) -> str | None:
        """Create a link between a project and a source."""
        link_id = str(uuid.uuid4())

        try:
            self._client.table(self.TABLE).upsert(
                {
                    "id": link_id,
                    "project_id": project_id,
                    "source_id": source_id,
                    "notes": notes,
                },
                on_conflict="project_id,source_id",
            ).execute()
            return link_id
        except Exception:
            return None

    async def unlink_source(self, project_id: str, source_id: str) -> bool:
        """Remove a link between a project and a source."""
        response = (
            self._client.table(self.TABLE)
            .delete()
            .eq("project_id", project_id)
            .eq("source_id", source_id)
            .execute()
        )

        return response.data is not None and len(response.data) > 0

    async def unlink_sources_by_type(self, project_id: str, source_type: str) -> int:
        """Remove all source links of a specific type for a project."""
        response = (
            self._client.table(self.TABLE)
            .delete()
            .eq("project_id", project_id)
            .eq("notes", source_type)
            .execute()
        )

        return len(response.data) if response.data else 0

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
        response = (
            self._client.table(self.TABLE)
            .select("project_id")
            .eq("source_id", source_id)
            .execute()
        )

        if not response.data:
            return []

        # Deduplicate
        return list({str(row["project_id"]) for row in response.data})

    async def count_links(self, project_id: str | None = None) -> int:
        """Count project-source links."""
        query = self._client.table(self.TABLE).select("*", count="exact")

        if project_id:
            query = query.eq("project_id", project_id)

        response = query.execute()
        return response.count or 0

    async def health_check(self) -> bool:
        """Check if the repository connection is healthy."""
        try:
            self._client.table(self.TABLE).select("id").limit(1).execute()
            return True
        except Exception:
            return False
