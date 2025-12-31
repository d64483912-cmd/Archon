"""
Project Creation Service Module for Archon

This module handles the complex project creation workflow including
AI-assisted documentation generation and progress tracking.
"""

# Removed direct logging import - using unified config
from datetime import UTC, datetime
from typing import Any

from src.core import get_project_repository
from src.core.domain.models import Project

from ...config.logfire_config import get_logger

logger = get_logger(__name__)


class ProjectCreationService:
    """Service class for advanced project creation with AI assistance"""

    def __init__(self, project_repository=None):
        """Initialize with optional project repository"""
        self.project_repository = project_repository or get_project_repository()

    async def create_project_with_ai(
        self,
        progress_id: str,
        title: str,
        description: str | None = None,
        github_repo: str | None = None,
        **kwargs,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Create a project with AI-assisted documentation generation.

        Args:
            progress_id: Progress tracking identifier
            title: Project title
            description: Project description
            github_repo: GitHub repository URL
            **kwargs: Additional project data

        Returns:
            Tuple of (success, result_dict)
        """
        logger.info(
            f"🏗️ [PROJECT-CREATION] Starting create_project_with_ai for progress_id: {progress_id}, title: {title}"
        )
        try:
            # Database setup step

            # Create project model
            project = Project(
                title=title,
                description=description or "",
                github_repo=github_repo,
                docs=[],  # Empty docs array to start - PRD will be added here by DocumentAgent
                features=kwargs.get("features", []),
                data=kwargs.get("data", []),
                pinned=kwargs.get("pinned", False),
            )

            # Create the project in database using repository
            created_project = await self.project_repository.create(project)
            if not created_project:
                raise RuntimeError(f"Failed to create project '{title}'")

            project_id = created_project.id
            logger.info(f"Created project {project_id} in database")

            # AI processing step

            # Generate AI documentation if API key is available
            ai_success = await self._generate_ai_documentation(
                progress_id, project_id, title, description, github_repo
            )

            # Final success - fetch complete project data
            final_project = await self.project_repository.get_by_id(project_id)

            if final_project:
                # Prepare project data for frontend
                project_data_for_frontend = {
                    "id": final_project.id,
                    "title": final_project.title,
                    "description": final_project.description or "",
                    "github_repo": final_project.github_repo,
                    "created_at": final_project.created_at,
                    "updated_at": final_project.updated_at,
                    "docs": final_project.docs if isinstance(final_project.docs, list) else [],
                    "features": final_project.features if isinstance(final_project.features, list) else [],
                    "data": final_project.data if isinstance(final_project.data, list) else [],
                    "pinned": final_project.pinned or False,
                    "technical_sources": [],  # Empty initially
                    "business_sources": [],  # Empty initially
                }

                return True, {
                    "project_id": project_id,
                    "project": project_data_for_frontend,
                    "ai_documentation_generated": ai_success,
                }
            else:
                # Fallback if we can't fetch the project
                return True, {"project_id": project_id, "ai_documentation_generated": ai_success}

        except Exception as e:
            logger.error(
                f"🚨 [PROJECT-CREATION] Project creation failed for progress_id={progress_id}, title={title}: {e}",
                exc_info=True,
            )
            return False, {"error": str(e)}

    async def _generate_ai_documentation(
        self,
        progress_id: str,
        project_id: str,
        title: str,
        description: str | None,
        github_repo: str | None,
    ) -> bool:
        """
        Generate AI documentation for the project.

        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if LLM provider is configured
            from ..credential_service import credential_service
            provider_config = await credential_service.get_active_provider("llm")

            if not provider_config:
                # No LLM provider configured, skip AI documentation
                return False

            # Import DocumentAgent (lazy import to avoid startup issues)
            from ...agents.document_agent import DocumentAgent



            # Initialize DocumentAgent
            document_agent = DocumentAgent()

            # Generate comprehensive PRD using conversation
            prd_request = f"Create a PRD document titled '{title} - Product Requirements Document' for a project called '{title}'"
            if description:
                prd_request += f" with the following description: {description}"
            if github_repo:
                prd_request += f" (GitHub repo: {github_repo})"

            # Create a progress callback for the document agent
            async def agent_progress_callback(update_data):
                pass  # Progress tracking removed

            # Run the document agent to create PRD
            agent_result = await document_agent.run_conversation(
                user_message=prd_request,
                project_id=project_id,
                user_id="system",
                progress_callback=agent_progress_callback,
            )

            if agent_result.success:

                return True
            else:
                return False

        except Exception as ai_error:
            logger.warning(f"AI generation failed, continuing with basic project: {ai_error}")

            return False
