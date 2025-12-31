"""
IVersionRepository - Abstract interface for document version operations.

Defines the contract for version management operations on archon_document_versions.
Implementations can use Supabase, PostgreSQL, or in-memory storage.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import DocumentVersion


class IVersionRepository(ABC):
    """
    Abstract interface for document version repository.

    Provides version history and rollback capabilities for project JSONB fields.
    """

    # =========================================================================
    # Query Operations
    # =========================================================================

    @abstractmethod
    async def get_versions(
        self,
        project_id: str,
        field_name: str | None = None,
        limit: int | None = None,
    ) -> list[DocumentVersion]:
        """
        Get version history for a project, optionally filtered by field.

        Args:
            project_id: The project UUID
            field_name: Optional field to filter (docs, features, data, prd)
            limit: Maximum number of versions to return

        Returns:
            List of DocumentVersion objects ordered by version_number descending
        """
        pass

    @abstractmethod
    async def get_version(
        self,
        project_id: str,
        field_name: str,
        version_number: int,
    ) -> DocumentVersion | None:
        """
        Get a specific version by project, field, and version number.

        Args:
            project_id: The project UUID
            field_name: The field name (docs, features, data, prd)
            version_number: The version number to retrieve

        Returns:
            DocumentVersion if found, None otherwise
        """
        pass

    @abstractmethod
    async def get_latest_version(
        self,
        project_id: str,
        field_name: str,
    ) -> DocumentVersion | None:
        """
        Get the latest version for a project field.

        Args:
            project_id: The project UUID
            field_name: The field name

        Returns:
            Latest DocumentVersion if any exist, None otherwise
        """
        pass

    @abstractmethod
    async def get_version_by_id(self, version_id: str) -> DocumentVersion | None:
        """
        Get a version by its unique ID.

        Args:
            version_id: The version UUID

        Returns:
            DocumentVersion if found, None otherwise
        """
        pass

    # =========================================================================
    # Mutation Operations
    # =========================================================================

    @abstractmethod
    async def create_version(self, version: DocumentVersion) -> str:
        """
        Create a new version record.

        Automatically determines the next version number for the project/field.

        Args:
            version: DocumentVersion object to create

        Returns:
            The ID of the created version
        """
        pass

    @abstractmethod
    async def delete_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """
        Delete version history for a project.

        Args:
            project_id: The project UUID
            field_name: Optional field to filter deletion

        Returns:
            Number of versions deleted
        """
        pass

    @abstractmethod
    async def delete_version(self, version_id: str) -> bool:
        """
        Delete a specific version.

        Args:
            version_id: The version UUID to delete

        Returns:
            True if deleted, False if not found
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def count_versions(
        self,
        project_id: str,
        field_name: str | None = None,
    ) -> int:
        """
        Count versions for a project.

        Args:
            project_id: The project UUID
            field_name: Optional field to filter

        Returns:
            Number of versions
        """
        pass

    @abstractmethod
    async def get_next_version_number(
        self,
        project_id: str,
        field_name: str,
    ) -> int:
        """
        Get the next version number for a project field.

        Args:
            project_id: The project UUID
            field_name: The field name

        Returns:
            Next version number (1 if no versions exist)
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
