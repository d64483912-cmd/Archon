"""
IProjectRepository interface - Abstract contract for project storage.

This interface defines all operations for storing and retrieving
projects. Implementations exist for Supabase, PostgreSQL, and in-memory backends.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import Project, ProjectStats


class IProjectRepository(ABC):
    """
    Abstract repository for project operations.

    Implementations:
        - SupabaseProjectRepository: Uses Supabase client
        - PostgresProjectRepository: Uses asyncpg
        - InMemoryProjectRepository: For unit testing

    All methods are async to support both sync and async backends.
    """

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    @abstractmethod
    async def create(self, project: Project) -> Project:
        """
        Create a new project.

        Args:
            project: Project to create (id will be generated)

        Returns:
            Created project with generated ID

        Raises:
            RepositoryError: If creation fails
        """
        pass

    @abstractmethod
    async def get_by_id(self, project_id: str) -> Project | None:
        """
        Get a project by ID.

        Args:
            project_id: Project UUID

        Returns:
            Project or None if not found
        """
        pass

    @abstractmethod
    async def get_all(self, include_content: bool = True) -> list[Project]:
        """
        Get all projects.

        Args:
            include_content: If True, includes docs, features, data fields.
                           If False, returns lightweight metadata only.

        Returns:
            List of projects ordered by created_at descending
        """
        pass

    @abstractmethod
    async def update(self, project_id: str, updates: dict[str, Any]) -> Project | None:
        """
        Update a project.

        Args:
            project_id: Project UUID
            updates: Dictionary of fields to update

        Returns:
            Updated project or None if not found

        Raises:
            RepositoryError: If update fails
        """
        pass

    @abstractmethod
    async def delete(self, project_id: str) -> bool:
        """
        Delete a project.

        Note: This should cascade delete related tasks.

        Args:
            project_id: Project UUID

        Returns:
            True if deleted, False if not found
        """
        pass

    # =========================================================================
    # Query Operations
    # =========================================================================

    @abstractmethod
    async def search(
        self,
        query: str,
        limit: int = 10,
    ) -> list[Project]:
        """
        Search projects by title or description.

        Args:
            query: Search query string
            limit: Maximum results to return

        Returns:
            List of matching projects
        """
        pass

    @abstractmethod
    async def count(self) -> int:
        """
        Count total projects.

        Returns:
            Total number of projects
        """
        pass

    @abstractmethod
    async def exists(self, project_id: str) -> bool:
        """
        Check if a project exists.

        Args:
            project_id: Project UUID

        Returns:
            True if exists, False otherwise
        """
        pass

    # =========================================================================
    # Feature Operations
    # =========================================================================

    @abstractmethod
    async def get_features(self, project_id: str) -> list[dict[str, Any]]:
        """
        Get features from a project's features field.

        Args:
            project_id: Project UUID

        Returns:
            List of feature objects

        Raises:
            RepositoryError: If project not found
        """
        pass

    @abstractmethod
    async def update_features(
        self, project_id: str, features: list[dict[str, Any]]
    ) -> bool:
        """
        Update a project's features field.

        Args:
            project_id: Project UUID
            features: New features list

        Returns:
            True if updated, False if project not found
        """
        pass

    # =========================================================================
    # Pinning Operations
    # =========================================================================

    @abstractmethod
    async def set_pinned(self, project_id: str, pinned: bool) -> bool:
        """
        Set a project's pinned status.

        Note: Only one project can be pinned at a time.
        If pinning, this should unpin any other pinned projects.

        Args:
            project_id: Project UUID
            pinned: Whether to pin or unpin

        Returns:
            True if updated, False if project not found
        """
        pass

    @abstractmethod
    async def get_pinned(self) -> Project | None:
        """
        Get the currently pinned project.

        Returns:
            Pinned project or None if no project is pinned
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def get_stats(self, project_id: str) -> ProjectStats | None:
        """
        Get statistics for a project.

        Args:
            project_id: Project UUID

        Returns:
            ProjectStats or None if project not found
        """
        pass

    # =========================================================================
    # Utility Operations
    # =========================================================================

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
