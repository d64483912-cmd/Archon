"""
IProjectSourceRepository interface.

Defines the contract for project-source link operations.
This table manages the many-to-many relationship between
projects and knowledge sources.
"""

from abc import ABC, abstractmethod

from ..models.project_source import ProjectSource


class IProjectSourceRepository(ABC):
    """Abstract interface for project-source link operations."""

    @abstractmethod
    async def get_sources_for_project(self, project_id: str) -> list[ProjectSource]:
        """
        Get all source links for a project.

        Args:
            project_id: The project ID

        Returns:
            List of ProjectSource links
        """
        pass

    @abstractmethod
    async def get_sources_by_type(
        self, project_id: str, source_type: str
    ) -> list[str]:
        """
        Get source IDs for a project filtered by type.

        Args:
            project_id: The project ID
            source_type: The type ("technical" or "business")

        Returns:
            List of source IDs
        """
        pass

    @abstractmethod
    async def link_source(
        self, project_id: str, source_id: str, notes: str | None = None
    ) -> str | None:
        """
        Create a link between a project and a source.

        Args:
            project_id: The project ID
            source_id: The source ID
            notes: Optional notes/type ("technical" or "business")

        Returns:
            The created link ID, or None if failed
        """
        pass

    @abstractmethod
    async def unlink_source(self, project_id: str, source_id: str) -> bool:
        """
        Remove a link between a project and a source.

        Args:
            project_id: The project ID
            source_id: The source ID

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    async def unlink_sources_by_type(self, project_id: str, source_type: str) -> int:
        """
        Remove all source links of a specific type for a project.

        Args:
            project_id: The project ID
            source_type: The type ("technical" or "business")

        Returns:
            Number of links deleted
        """
        pass

    @abstractmethod
    async def replace_sources_by_type(
        self, project_id: str, source_type: str, source_ids: list[str]
    ) -> tuple[int, int]:
        """
        Replace all sources of a type with new ones.

        Args:
            project_id: The project ID
            source_type: The type ("technical" or "business")
            source_ids: List of new source IDs

        Returns:
            Tuple of (success_count, failed_count)
        """
        pass

    @abstractmethod
    async def get_projects_for_source(self, source_id: str) -> list[str]:
        """
        Get all project IDs that link to a source.

        Args:
            source_id: The source ID

        Returns:
            List of project IDs
        """
        pass

    @abstractmethod
    async def count_links(self, project_id: str | None = None) -> int:
        """
        Count project-source links.

        Args:
            project_id: Optional project ID to filter by

        Returns:
            Number of links
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository connection is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
