"""
Task Service Module for Archon

This module provides core business logic for task operations that can be
shared between MCP tools and FastAPI endpoints.

Uses ITaskRepository for database abstraction - supports Supabase, PostgreSQL,
or in-memory backends based on REPOSITORY_TYPE environment variable.
"""

from typing import Any

from src.core import get_task_repository
from src.core.domain.interfaces import ITaskRepository
from src.core.domain.models import Task, TaskStatus

from ...config.logfire_config import get_logger

logger = get_logger(__name__)

# Task updates are handled via polling - no broadcasting needed


class TaskService:
    """Service class for task operations"""

    VALID_STATUSES = ["todo", "doing", "review", "done"]
    VALID_PRIORITIES = ["low", "medium", "high", "critical"]

    def __init__(self, task_repository: ITaskRepository | None = None):
        """
        Initialize with optional repository.

        Args:
            task_repository: Repository for task operations. If None, uses container.
        """
        self.task_repository = task_repository or get_task_repository()

    def validate_status(self, status: str) -> tuple[bool, str]:
        """Validate task status"""
        if status not in self.VALID_STATUSES:
            return (
                False,
                f"Invalid status '{status}'. Must be one of: {', '.join(self.VALID_STATUSES)}",
            )
        return True, ""

    def validate_assignee(self, assignee: str) -> tuple[bool, str]:
        """Validate task assignee"""
        if not assignee or not isinstance(assignee, str) or len(assignee.strip()) == 0:
            return False, "Assignee must be a non-empty string"
        return True, ""

    def validate_priority(self, priority: str) -> tuple[bool, str]:
        """Validate task priority against allowed enum values"""
        if priority not in self.VALID_PRIORITIES:
            return (
                False,
                f"Invalid priority '{priority}'. Must be one of: {', '.join(self.VALID_PRIORITIES)}",
            )
        return True, ""

    async def create_task(
        self,
        project_id: str,
        title: str,
        description: str = "",
        assignee: str = "User",
        task_order: int = 0,
        priority: str = "medium",
        feature: str | None = None,
        sources: list[dict[str, Any]] | None = None,
        code_examples: list[dict[str, Any]] | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Create a new task under a project with automatic reordering.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Validate inputs
            if not title or not isinstance(title, str) or len(title.strip()) == 0:
                return False, {"error": "Task title is required and must be a non-empty string"}

            if not project_id or not isinstance(project_id, str):
                return False, {"error": "Project ID is required and must be a string"}

            # Validate assignee
            is_valid, error_msg = self.validate_assignee(assignee)
            if not is_valid:
                return False, {"error": error_msg}

            # Validate priority
            is_valid, error_msg = self.validate_priority(priority)
            if not is_valid:
                return False, {"error": error_msg}

            task_status = TaskStatus.TODO

            # REORDERING LOGIC: If inserting at a specific position, increment existing tasks
            if task_order > 0:
                reordered_count = await self.task_repository.reorder_tasks(
                    project_id=project_id,
                    status=task_status,
                    starting_order=task_order,
                )
                if reordered_count > 0:
                    logger.info(f"Reordering {reordered_count} existing tasks")

            # Create task model
            task = Task(
                project_id=project_id,
                title=title,
                description=description,
                status=task_status,
                assignee=assignee,
                task_order=task_order,
                priority=priority,
                feature=feature,
                sources=sources or [],
                code_examples=code_examples or [],
            )

            # Create via repository
            created_task = await self.task_repository.create(task)

            return True, {
                "task": {
                    "id": created_task.id,
                    "project_id": created_task.project_id,
                    "title": created_task.title,
                    "description": created_task.description,
                    "status": created_task.status.value if isinstance(created_task.status, TaskStatus) else created_task.status,
                    "assignee": created_task.assignee,
                    "task_order": created_task.task_order,
                    "priority": created_task.priority,
                    "created_at": created_task.created_at,
                }
            }

        except Exception as e:
            logger.error(f"Error creating task: {e}")
            return False, {"error": f"Error creating task: {str(e)}"}

    async def list_tasks(
        self,
        project_id: str | None = None,
        status: str | None = None,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
        include_archived: bool = False,
        search_query: str | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        List tasks with various filters.

        Args:
            project_id: Filter by project
            status: Filter by status
            include_closed: Include done tasks
            exclude_large_fields: If True, excludes sources and code_examples fields
            include_archived: If True, includes archived tasks
            search_query: Keyword search in title, description, and feature fields

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Track filters for debugging
            filters_applied = []

            if search_query:
                # Use search method for keyword queries
                tasks_list = await self.task_repository.search(
                    query=search_query,
                    project_id=project_id,
                    include_archived=include_archived,
                    include_closed=include_closed,
                )
                filters_applied.append(f"search={search_query}")
            elif status:
                # Validate status
                is_valid, error_msg = self.validate_status(status)
                if not is_valid:
                    return False, {"error": error_msg}

                # Filter by status
                task_status = TaskStatus(status)
                tasks_list = await self.task_repository.get_by_status(
                    status=task_status,
                    project_id=project_id,
                    include_archived=include_archived,
                )
                filters_applied.append(f"status={status}")
            elif project_id:
                # Filter by project
                tasks_list = await self.task_repository.get_by_project(
                    project_id=project_id,
                    include_archived=include_archived,
                    include_closed=include_closed,
                    exclude_large_fields=exclude_large_fields,
                )
                filters_applied.append(f"project_id={project_id}")
            else:
                # Get all tasks
                tasks_list = await self.task_repository.get_all(
                    include_archived=include_archived,
                    include_closed=include_closed,
                    exclude_large_fields=exclude_large_fields,
                )

            if not include_closed and not status:
                filters_applied.append("excluding closed tasks")

            # Debug logging
            if tasks_list:
                status_counts = {}
                for task in tasks_list:
                    task_status_val = task.status.value if isinstance(task.status, TaskStatus) else task.status
                    status_counts[task_status_val] = status_counts.get(task_status_val, 0) + 1
                logger.debug(
                    f"Retrieved {len(tasks_list)} tasks. Status distribution: {status_counts}"
                )

            # Convert to dict format
            tasks = []
            for task in tasks_list:
                task_data = {
                    "id": task.id,
                    "project_id": task.project_id,
                    "title": task.title,
                    "description": task.description,
                    "status": task.status.value if isinstance(task.status, TaskStatus) else task.status,
                    "assignee": task.assignee,
                    "task_order": task.task_order,
                    "priority": task.priority,
                    "feature": task.feature,
                    "created_at": task.created_at,
                    "updated_at": task.updated_at,
                    "archived": task.archived,
                }

                if not exclude_large_fields:
                    task_data["sources"] = task.sources
                    task_data["code_examples"] = task.code_examples
                else:
                    task_data["stats"] = {
                        "sources_count": len(task.sources) if task.sources else 0,
                        "code_examples_count": len(task.code_examples) if task.code_examples else 0,
                    }

                tasks.append(task_data)

            filter_info = filters_applied if filters_applied else ["none"]

            return True, {
                "tasks": tasks,
                "total_count": len(tasks),
                "filters_applied": ", ".join(filter_info),
                "include_closed": include_closed,
            }

        except Exception as e:
            logger.error(f"Error listing tasks: {e}")
            return False, {"error": f"Error listing tasks: {str(e)}"}

    async def get_task(self, task_id: str) -> tuple[bool, dict[str, Any]]:
        """
        Get a specific task by ID.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            task = await self.task_repository.get_by_id(task_id)

            if task:
                task_dict = {
                    "id": task.id,
                    "project_id": task.project_id,
                    "parent_task_id": task.parent_task_id,
                    "title": task.title,
                    "description": task.description,
                    "status": task.status.value if isinstance(task.status, TaskStatus) else task.status,
                    "assignee": task.assignee,
                    "task_order": task.task_order,
                    "priority": task.priority,
                    "feature": task.feature,
                    "sources": task.sources,
                    "code_examples": task.code_examples,
                    "archived": task.archived,
                    "archived_at": task.archived_at,
                    "archived_by": task.archived_by,
                    "created_at": task.created_at,
                    "updated_at": task.updated_at,
                }
                return True, {"task": task_dict}
            else:
                return False, {"error": f"Task with ID {task_id} not found"}

        except Exception as e:
            logger.error(f"Error getting task: {e}")
            return False, {"error": f"Error getting task: {str(e)}"}

    async def update_task(
        self, task_id: str, update_fields: dict[str, Any]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Update task with specified fields.

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # Validate fields before update
            if "status" in update_fields:
                is_valid, error_msg = self.validate_status(update_fields["status"])
                if not is_valid:
                    return False, {"error": error_msg}

            if "assignee" in update_fields:
                is_valid, error_msg = self.validate_assignee(update_fields["assignee"])
                if not is_valid:
                    return False, {"error": error_msg}

            if "priority" in update_fields:
                is_valid, error_msg = self.validate_priority(update_fields["priority"])
                if not is_valid:
                    return False, {"error": error_msg}

            # Update task via repository
            task = await self.task_repository.update(task_id, update_fields)

            if task:
                task_dict = {
                    "id": task.id,
                    "project_id": task.project_id,
                    "title": task.title,
                    "description": task.description,
                    "status": task.status.value if isinstance(task.status, TaskStatus) else task.status,
                    "assignee": task.assignee,
                    "task_order": task.task_order,
                    "priority": task.priority,
                    "feature": task.feature,
                    "sources": task.sources,
                    "code_examples": task.code_examples,
                    "archived": task.archived,
                    "created_at": task.created_at,
                    "updated_at": task.updated_at,
                }
                return True, {"task": task_dict, "message": "Task updated successfully"}
            else:
                return False, {"error": f"Task with ID {task_id} not found"}

        except Exception as e:
            logger.error(f"Error updating task: {e}")
            return False, {"error": f"Error updating task: {str(e)}"}

    async def archive_task(
        self, task_id: str, archived_by: str = "mcp"
    ) -> tuple[bool, dict[str, Any]]:
        """
        Archive a task and all its subtasks (soft delete).

        Returns:
            Tuple of (success, result_dict)
        """
        try:
            # First, check if task exists and is not already archived
            task = await self.task_repository.get_by_id(task_id)
            if not task:
                return False, {"error": f"Task with ID {task_id} not found"}

            if task.archived is True:
                return False, {"error": f"Task with ID {task_id} is already archived"}

            # Archive the task
            archived_task = await self.task_repository.archive(task_id, archived_by)

            if archived_task:
                return True, {"task_id": task_id, "message": "Task archived successfully"}
            else:
                return False, {"error": f"Failed to archive task {task_id}"}

        except Exception as e:
            logger.error(f"Error archiving task: {e}")
            return False, {"error": f"Error archiving task: {str(e)}"}

    async def get_all_project_task_counts(
        self,
    ) -> tuple[bool, dict[str, dict[str, int]]]:
        """
        Get task counts for all projects in a single optimized query.

        Returns task counts grouped by project_id and status.

        Returns:
            Tuple of (success, counts_dict) where counts_dict is:
            {"project-id": {"todo": 5, "doing": 2, "review": 3, "done": 10}}
        """
        try:
            logger.debug("Fetching task counts for all projects in batch")

            counts_by_project = await self.task_repository.get_all_project_counts()

            # Convert TaskCounts to dict format
            result = {}
            for project_id, counts in counts_by_project.items():
                result[project_id] = {
                    "todo": counts.todo,
                    "doing": counts.doing,
                    "review": counts.review,
                    "done": counts.done,
                }

            logger.debug(f"Task counts fetched for {len(result)} projects")

            return True, result

        except Exception as e:
            logger.error(f"Error fetching task counts: {e}")
            return False, {"error": f"Error fetching task counts: {str(e)}"}
