"""
SupabaseProjectRepository - Supabase implementation of IProjectRepository.

Uses the Supabase Python client for CRUD operations on archon_projects table.
"""

import logging
import os
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import IProjectRepository
from ...domain.models import Project, ProjectStats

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
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set")

    return create_client(url, key)


class SupabaseProjectRepository(IProjectRepository):
    """
    Supabase implementation of project repository.

    Uses Supabase client for CRUD operations on archon_projects.

    Table:
        - archon_projects: Project storage
    """

    TABLE = "archon_projects"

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
    # CRUD Operations
    # =========================================================================

    async def create(self, project: Project) -> Project:
        """Create a new project."""
        data = project.to_insert_dict()

        response = self._client.table(self.TABLE).insert(data).execute()

        if not response.data or len(response.data) == 0:
            raise RuntimeError(f"Failed to create project: {project.title}")

        row = response.data[0]
        return self._row_to_project(row)

    async def get_by_id(self, project_id: str) -> Project | None:
        """Get a project by ID."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("id", project_id)
            .single()
            .execute()
        )

        if not response.data:
            return None

        return self._row_to_project(response.data)

    async def get_all(self, include_content: bool = True) -> list[Project]:
        """Get all projects."""
        if include_content:
            columns = "*"
        else:
            columns = "id,title,description,github_repo,pinned,created_at,updated_at"

        response = (
            self._client.table(self.TABLE)
            .select(columns)
            .order("created_at", desc=True)
            .execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(self._row_to_project(row))

        return results

    async def update(self, project_id: str, updates: dict[str, Any]) -> Project | None:
        """Update a project."""
        if not updates:
            return await self.get_by_id(project_id)

        response = (
            self._client.table(self.TABLE)
            .update(updates)
            .eq("id", project_id)
            .execute()
        )

        if not response.data or len(response.data) == 0:
            return None

        return self._row_to_project(response.data[0])

    async def delete(self, project_id: str) -> bool:
        """Delete a project."""
        response = (
            self._client.table(self.TABLE)
            .delete()
            .eq("id", project_id)
            .execute()
        )

        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Query Operations
    # =========================================================================

    async def search(self, query: str, limit: int = 10) -> list[Project]:
        """Search projects by title or description."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .or_(f"title.ilike.%{query}%,description.ilike.%{query}%")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        results = []
        if response.data:
            for row in response.data:
                results.append(self._row_to_project(row))

        return results

    async def count(self) -> int:
        """Count total projects."""
        response = (
            self._client.table(self.TABLE)
            .select("*", count="exact")
            .execute()
        )
        return response.count or 0

    async def exists(self, project_id: str) -> bool:
        """Check if a project exists."""
        response = (
            self._client.table(self.TABLE)
            .select("id")
            .eq("id", project_id)
            .execute()
        )
        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Feature Operations
    # =========================================================================

    async def get_features(self, project_id: str) -> list[dict[str, Any]]:
        """Get features from a project's features field."""
        response = (
            self._client.table(self.TABLE)
            .select("features")
            .eq("id", project_id)
            .single()
            .execute()
        )

        if not response.data:
            raise RuntimeError(f"Project not found: {project_id}")

        features = response.data.get("features", [])
        if isinstance(features, list):
            return features
        return []

    async def update_features(
        self, project_id: str, features: list[dict[str, Any]]
    ) -> bool:
        """Update a project's features field."""
        response = (
            self._client.table(self.TABLE)
            .update({"features": features})
            .eq("id", project_id)
            .execute()
        )

        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Pinning Operations
    # =========================================================================

    async def set_pinned(self, project_id: str, pinned: bool) -> bool:
        """Set a project's pinned status."""
        # If pinning, unpin all others first
        if pinned:
            self._client.table(self.TABLE).update({"pinned": False}).eq(
                "pinned", True
            ).execute()

        response = (
            self._client.table(self.TABLE)
            .update({"pinned": pinned})
            .eq("id", project_id)
            .execute()
        )

        return response.data is not None and len(response.data) > 0

    async def get_pinned(self) -> Project | None:
        """Get the currently pinned project."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("pinned", True)
            .limit(1)
            .execute()
        )

        if not response.data or len(response.data) == 0:
            return None

        return self._row_to_project(response.data[0])

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def get_stats(self, project_id: str) -> ProjectStats | None:
        """Get statistics for a project."""
        response = (
            self._client.table(self.TABLE)
            .select("docs,features,data")
            .eq("id", project_id)
            .single()
            .execute()
        )

        if not response.data:
            return None

        row = response.data
        docs = row.get("docs", [])
        features = row.get("features", [])
        data = row.get("data", [])

        return ProjectStats(
            docs_count=len(docs) if isinstance(docs, list) else 0,
            features_count=len(features) if isinstance(features, list) else 0,
            has_data=bool(data) and (isinstance(data, list) and len(data) > 0),
        )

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

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _row_to_project(self, row: dict[str, Any]) -> Project:
        """Convert a database row to a Project model."""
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
