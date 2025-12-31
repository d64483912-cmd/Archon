"""
Project Service Module for Archon

This module provides core business logic for project operations that can be
shared between MCP tools and FastAPI endpoints. It follows the pattern of
separating business logic from transport-specific code.

Uses IProjectRepository for database abstraction - supports Supabase, PostgreSQL,
or in-memory backends based on REPOSITORY_TYPE environment variable.
"""

from typing import Any

from src.core import get_project_repository
from src.core.domain.interfaces import IProjectRepository
from src.core.domain.models import Project
from src.server.utils import get_supabase_client

from ...config.logfire_config import get_logger

logger = get_logger(__name__)


class ProjectService:
    """Service class for project operations"""

    def __init__(
        self,
        project_repository: IProjectRepository | None = None,
        supabase_client=None,
    ):
        """
        Initialize with optional repository.

        Args:
            project_repository: Repository for project operations. If None, uses container.
            supabase_client: Legacy Supabase client for cross-table queries (sources).
        """
        self.project_repository = project_repository or get_project_repository()
        # Keep supabase_client for cross-table queries (project_sources, sources)
        # These will be refactored when source repositories are implemented
        self._supabase_client = supabase_client or get_supabase_client()

    async def create_project(
        self, title: str, github_repo: str = None
    ) -> tuple[bool, dict[str, Any]]:
        """
        Create a new project with optional GitHub repo.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Validate inputs
            if not title or not isinstance(title, str) or len(title.strip()) == 0:
                return False, {
                    "error": "Project title is required and must be a non-empty string"
                }

            # Create project model
            project = Project(
                title=title.strip(),
                github_repo=github_repo.strip() if github_repo else None,
                docs=[],
                features=[],
                data=[],
            )

            # Create via repository
            created_project = await self.project_repository.create(project)
            logger.info(f"Project created successfully with ID: {created_project.id}")

            return True, {
                "project": {
                    "id": created_project.id,
                    "title": created_project.title,
                    "github_repo": created_project.github_repo,
                    "created_at": created_project.created_at,
                }
            }

        except Exception as e:
            logger.error(f"Error creating project: {e}")
            return False, {"error": f"Database error: {str(e)}"}

    async def list_projects(
        self, include_content: bool = True
    ) -> tuple[bool, dict[str, Any]]:
        """
        List all projects.

        Args:
            include_content: If True (default), includes docs, features, data fields.
                           If False, returns lightweight metadata only with counts.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Get all projects from repository
            all_projects = await self.project_repository.get_all(
                include_content=include_content
            )

            if include_content:
                # Full project data
                projects = []
                for project in all_projects:
                    projects.append({
                        "id": project.id,
                        "title": project.title,
                        "github_repo": project.github_repo,
                        "created_at": project.created_at,
                        "updated_at": project.updated_at,
                        "pinned": project.pinned,
                        "description": project.description or "",
                        "docs": project.docs,
                        "features": project.features if isinstance(project.features, list) else [],
                        "data": project.data if isinstance(project.data, list) else [],
                    })
            else:
                # Lightweight response with stats
                projects = []
                for project in all_projects:
                    docs_count = len(project.docs) if isinstance(project.docs, list) else 0
                    features = project.features if isinstance(project.features, list) else []
                    features_count = len(features)
                    data = project.data if isinstance(project.data, list) else []
                    has_data = bool(data)

                    projects.append({
                        "id": project.id,
                        "title": project.title,
                        "github_repo": project.github_repo,
                        "created_at": project.created_at,
                        "updated_at": project.updated_at,
                        "pinned": project.pinned,
                        "description": project.description or "",
                        "stats": {
                            "docs_count": docs_count,
                            "features_count": features_count,
                            "has_data": has_data,
                        },
                    })

            return True, {"projects": projects, "total_count": len(projects)}

        except Exception as e:
            logger.error(f"Error listing projects: {e}")
            return False, {"error": f"Error listing projects: {str(e)}"}

    async def get_project(self, project_id: str) -> tuple[bool, dict[str, Any]]:
        """
        Get a specific project by ID.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            project = await self.project_repository.get_by_id(project_id)

            if project:
                # Convert to dict
                project_dict = {
                    "id": project.id,
                    "title": project.title,
                    "description": project.description,
                    "github_repo": project.github_repo,
                    "docs": project.docs,
                    "features": project.features,
                    "data": project.data,
                    "pinned": project.pinned,
                    "created_at": project.created_at,
                    "updated_at": project.updated_at,
                }

                # Get linked sources (cross-table query - will be refactored with source repository)
                technical_sources = []
                business_sources = []

                try:
                    # Get source IDs from project_sources table
                    sources_response = (
                        self._supabase_client.table("archon_project_sources")
                        .select("source_id, notes")
                        .eq("project_id", project.id)
                        .execute()
                    )

                    # Collect source IDs by type
                    technical_source_ids = []
                    business_source_ids = []

                    for source_link in sources_response.data:
                        if source_link.get("notes") == "technical":
                            technical_source_ids.append(source_link["source_id"])
                        elif source_link.get("notes") == "business":
                            business_source_ids.append(source_link["source_id"])

                    # Fetch full source objects
                    if technical_source_ids:
                        tech_sources_response = (
                            self._supabase_client.table("archon_sources")
                            .select("*")
                            .in_("source_id", technical_source_ids)
                            .execute()
                        )
                        technical_sources = tech_sources_response.data

                    if business_source_ids:
                        biz_sources_response = (
                            self._supabase_client.table("archon_sources")
                            .select("*")
                            .in_("source_id", business_source_ids)
                            .execute()
                        )
                        business_sources = biz_sources_response.data

                except Exception as e:
                    logger.warning(
                        f"Failed to retrieve linked sources for project {project.id}: {e}"
                    )

                # Add sources to project data
                project_dict["technical_sources"] = technical_sources
                project_dict["business_sources"] = business_sources

                return True, {"project": project_dict}
            else:
                return False, {"error": f"Project with ID {project_id} not found"}

        except Exception as e:
            logger.error(f"Error getting project: {e}")
            return False, {"error": f"Error getting project: {str(e)}"}

    async def delete_project(self, project_id: str) -> tuple[bool, dict[str, Any]]:
        """
        Delete a project and all its associated tasks.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # First, check if project exists
            exists = await self.project_repository.exists(project_id)
            if not exists:
                return False, {"error": f"Project with ID {project_id} not found"}

            # Get task count for reporting (cross-table query)
            try:
                tasks_response = (
                    self._supabase_client.table("archon_tasks")
                    .select("id")
                    .eq("project_id", project_id)
                    .execute()
                )
                tasks_count = len(tasks_response.data) if tasks_response.data else 0
            except Exception:
                tasks_count = 0

            # Delete the project (tasks will be deleted by cascade)
            deleted = await self.project_repository.delete(project_id)

            if deleted:
                return True, {
                    "project_id": project_id,
                    "deleted_tasks": tasks_count,
                    "message": "Project deleted successfully",
                }
            else:
                return False, {"error": f"Failed to delete project {project_id}"}

        except Exception as e:
            logger.error(f"Error deleting project: {e}")
            return False, {"error": f"Error deleting project: {str(e)}"}

    async def get_project_features(
        self, project_id: str
    ) -> tuple[bool, dict[str, Any]]:
        """
        Get features from a project's features JSONB field.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            features = await self.project_repository.get_features(project_id)

            # Extract feature labels for dropdown options
            feature_options = []
            for feature in features:
                if (
                    isinstance(feature, dict)
                    and "data" in feature
                    and "label" in feature["data"]
                ):
                    feature_options.append({
                        "id": feature.get("id", ""),
                        "label": feature["data"]["label"],
                        "type": feature["data"].get("type", ""),
                        "feature_type": feature.get("type", "page"),
                    })

            return True, {"features": feature_options, "count": len(feature_options)}

        except RuntimeError as e:
            # Project not found
            return False, {"error": str(e)}
        except Exception as e:
            logger.error(f"Error getting project features: {e}")
            return False, {"error": f"Error getting project features: {str(e)}"}

    async def update_project(
        self, project_id: str, update_fields: dict[str, Any]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Update a project with specified fields.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Handle pinning logic - only one project can be pinned at a time
            if update_fields.get("pinned") is True:
                await self.project_repository.set_pinned(project_id, True)
                # Remove pinned from update_fields since set_pinned handles it
                update_fields = {k: v for k, v in update_fields.items() if k != "pinned"}

            # If there are other fields to update
            if update_fields:
                project = await self.project_repository.update(project_id, update_fields)
            else:
                # Only pinned was updated, fetch current state
                project = await self.project_repository.get_by_id(project_id)

            if project:
                project_dict = {
                    "id": project.id,
                    "title": project.title,
                    "description": project.description,
                    "github_repo": project.github_repo,
                    "docs": project.docs,
                    "features": project.features,
                    "data": project.data,
                    "pinned": project.pinned,
                    "created_at": project.created_at,
                    "updated_at": project.updated_at,
                }
                return True, {
                    "project": project_dict,
                    "message": "Project updated successfully",
                }
            else:
                return False, {"error": f"Project with ID {project_id} not found"}

        except Exception as e:
            logger.error(f"Error updating project: {e}")
            return False, {"error": f"Error updating project: {str(e)}"}
