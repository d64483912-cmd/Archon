"""
Versioning Service Module for Archon

This module provides core business logic for document versioning operations
that can be shared between MCP tools and FastAPI endpoints.

Uses repository abstractions for database-agnostic operations.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from src.core import (
    DocumentVersion,
    get_project_repository,
    get_version_repository,
)

from ...config.logfire_config import get_logger

if TYPE_CHECKING:
    from src.core.domain.interfaces import IProjectRepository, IVersionRepository

logger = get_logger(__name__)


class VersioningService:
    """Service class for document versioning operations"""

    def __init__(
        self,
        version_repository: "IVersionRepository | None" = None,
        project_repository: "IProjectRepository | None" = None,
    ):
        """Initialize with optional repository instances for dependency injection."""
        self._version_repository = version_repository
        self._project_repository = project_repository

    @property
    def version_repository(self) -> "IVersionRepository":
        """Lazy-load version repository."""
        if self._version_repository is None:
            self._version_repository = get_version_repository()
        return self._version_repository

    @property
    def project_repository(self) -> "IProjectRepository":
        """Lazy-load project repository."""
        if self._project_repository is None:
            self._project_repository = get_project_repository()
        return self._project_repository

    async def create_version(
        self,
        project_id: str,
        field_name: str,
        content: dict[str, Any] | list[dict[str, Any]],
        change_summary: str | None = None,
        change_type: str = "update",
        document_id: str | None = None,
        created_by: str = "system",
    ) -> tuple[bool, dict[str, Any]]:
        """
        Create a version snapshot for a project JSONB field.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Get next version number
            next_version = await self.version_repository.get_next_version_number(
                project_id, field_name
            )

            # Create version model
            version = DocumentVersion(
                project_id=project_id,
                field_name=field_name,
                version_number=next_version,
                content=content,
                change_summary=change_summary or f"{change_type.capitalize()} {field_name}",
                change_type=change_type,
                document_id=document_id,
                created_by=created_by,
            )

            # Create version in repository
            version_id = await self.version_repository.create_version(version)

            if version_id:
                # Get the created version to return full data
                created_version = await self.version_repository.get_version_by_id(version_id)
                return True, {
                    "version": created_version.model_dump() if created_version else {"id": version_id},
                    "project_id": project_id,
                    "field_name": field_name,
                    "version_number": next_version,
                }
            else:
                return False, {"error": "Failed to create version snapshot"}

        except Exception as e:
            logger.error(f"Error creating version: {e}")
            return False, {"error": f"Error creating version: {str(e)}"}

    async def list_versions(
        self, project_id: str, field_name: str | None = None
    ) -> tuple[bool, dict[str, Any]]:
        """
        Get version history for project JSONB fields.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Get versions from repository
            versions = await self.version_repository.get_versions(
                project_id, field_name=field_name
            )

            # Convert to dicts for response
            versions_data = [v.model_dump() for v in versions]

            return True, {
                "project_id": project_id,
                "field_name": field_name,
                "versions": versions_data,
                "total_count": len(versions_data),
            }

        except Exception as e:
            logger.error(f"Error getting version history: {e}")
            return False, {"error": f"Error getting version history: {str(e)}"}

    async def get_version_content(
        self, project_id: str, field_name: str, version_number: int
    ) -> tuple[bool, dict[str, Any]]:
        """
        Get the content of a specific version.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Get specific version from repository
            version = await self.version_repository.get_version(
                project_id, field_name, version_number
            )

            if version:
                return True, {
                    "version": version.model_dump(),
                    "content": version.content,
                    "field_name": field_name,
                    "version_number": version_number,
                }
            else:
                return False, {"error": f"Version {version_number} not found for {field_name}"}

        except Exception as e:
            logger.error(f"Error getting version content: {e}")
            return False, {"error": f"Error getting version content: {str(e)}"}

    async def restore_version(
        self, project_id: str, field_name: str, version_number: int, restored_by: str = "system"
    ) -> tuple[bool, dict[str, Any]]:
        """
        Restore a project JSONB field to a specific version.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Get the version to restore
            version_to_restore = await self.version_repository.get_version(
                project_id, field_name, version_number
            )

            if not version_to_restore:
                return False, {
                    "error": f"Version {version_number} not found for {field_name} in project {project_id}"
                }

            content_to_restore = version_to_restore.content

            # Get current project content for backup
            project = await self.project_repository.get_by_id(project_id)
            if project:
                current_content = getattr(project, field_name, {})
                if current_content is None:
                    current_content = {}

                # Create backup version before restore
                backup_result = await self.create_version(
                    project_id=project_id,
                    field_name=field_name,
                    content=current_content,
                    change_summary=f"Backup before restoring to version {version_number}",
                    change_type="backup",
                    created_by=restored_by,
                )

                if not backup_result[0]:
                    logger.warning(f"Failed to create backup version: {backup_result[1]}")

            # Restore the content to project
            update_data = {
                field_name: content_to_restore,
                "updated_at": datetime.now().isoformat(),
            }

            updated_project = await self.project_repository.update(project_id, update_data)

            if updated_project:
                # Create restore version record
                await self.create_version(
                    project_id=project_id,
                    field_name=field_name,
                    content=content_to_restore,
                    change_summary=f"Restored to version {version_number}",
                    change_type="restore",
                    created_by=restored_by,
                )

                return True, {
                    "project_id": project_id,
                    "field_name": field_name,
                    "restored_version": version_number,
                    "restored_by": restored_by,
                }
            else:
                return False, {"error": "Failed to restore version"}

        except Exception as e:
            logger.error(f"Error restoring version: {e}")
            return False, {"error": f"Error restoring version: {str(e)}"}
