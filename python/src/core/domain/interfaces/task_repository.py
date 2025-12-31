"""
ITaskRepository interface - Abstract contract for task storage.

This interface defines all operations for storing and retrieving
tasks. Implementations exist for Supabase, PostgreSQL, and in-memory backends.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import Task, TaskCounts, TaskStats, TaskStatus


class ITaskRepository(ABC):
    """
    Abstract repository for task operations.

    Implementations:
        - SupabaseTaskRepository: Uses Supabase client
        - PostgresTaskRepository: Uses asyncpg
        - InMemoryTaskRepository: For unit testing

    All methods are async to support both sync and async backends.
    """

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    @abstractmethod
    async def create(self, task: Task) -> Task:
        """
        Create a new task.

        Args:
            task: Task to create (id will be generated)

        Returns:
            Created task with generated ID

        Raises:
            RepositoryError: If creation fails
        """
        pass

    @abstractmethod
    async def get_by_id(self, task_id: str) -> Task | None:
        """
        Get a task by ID.

        Args:
            task_id: Task UUID

        Returns:
            Task or None if not found
        """
        pass

    @abstractmethod
    async def update(self, task_id: str, updates: dict[str, Any]) -> Task | None:
        """
        Update a task.

        Args:
            task_id: Task UUID
            updates: Dictionary of fields to update

        Returns:
            Updated task or None if not found

        Raises:
            RepositoryError: If update fails
        """
        pass

    @abstractmethod
    async def delete(self, task_id: str) -> bool:
        """
        Delete a task (hard delete).

        Args:
            task_id: Task UUID

        Returns:
            True if deleted, False if not found
        """
        pass

    # =========================================================================
    # Query Operations
    # =========================================================================

    @abstractmethod
    async def get_all(
        self,
        include_archived: bool = False,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
    ) -> list[Task]:
        """
        Get all tasks.

        Args:
            include_archived: Include archived tasks
            include_closed: Include done tasks
            exclude_large_fields: Exclude sources and code_examples

        Returns:
            List of tasks ordered by task_order, created_at
        """
        pass

    @abstractmethod
    async def get_by_project(
        self,
        project_id: str,
        include_archived: bool = False,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
    ) -> list[Task]:
        """
        Get tasks for a specific project.

        Args:
            project_id: Project UUID
            include_archived: Include archived tasks
            include_closed: Include done tasks
            exclude_large_fields: Exclude sources and code_examples

        Returns:
            List of tasks ordered by task_order, created_at
        """
        pass

    @abstractmethod
    async def get_by_status(
        self,
        status: TaskStatus,
        project_id: str | None = None,
        include_archived: bool = False,
    ) -> list[Task]:
        """
        Get tasks by status.

        Args:
            status: Task status to filter by
            project_id: Optional project filter
            include_archived: Include archived tasks

        Returns:
            List of tasks with the specified status
        """
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        project_id: str | None = None,
        include_archived: bool = False,
        include_closed: bool = False,
        limit: int = 50,
    ) -> list[Task]:
        """
        Search tasks by title, description, or feature.

        Args:
            query: Search query string
            project_id: Optional project filter
            include_archived: Include archived tasks
            include_closed: Include done tasks
            limit: Maximum results to return

        Returns:
            List of matching tasks
        """
        pass

    @abstractmethod
    async def count(self, project_id: str | None = None) -> int:
        """
        Count tasks.

        Args:
            project_id: Optional project filter

        Returns:
            Total number of tasks
        """
        pass

    @abstractmethod
    async def exists(self, task_id: str) -> bool:
        """
        Check if a task exists.

        Args:
            task_id: Task UUID

        Returns:
            True if exists, False otherwise
        """
        pass

    # =========================================================================
    # Status Operations
    # =========================================================================

    @abstractmethod
    async def update_status(self, task_id: str, status: TaskStatus) -> Task | None:
        """
        Update a task's status.

        Args:
            task_id: Task UUID
            status: New status

        Returns:
            Updated task or None if not found
        """
        pass

    @abstractmethod
    async def archive(self, task_id: str, archived_by: str = "system") -> Task | None:
        """
        Archive a task (soft delete).

        Args:
            task_id: Task UUID
            archived_by: Who is archiving the task

        Returns:
            Archived task or None if not found
        """
        pass

    @abstractmethod
    async def unarchive(self, task_id: str) -> Task | None:
        """
        Unarchive a task.

        Args:
            task_id: Task UUID

        Returns:
            Unarchived task or None if not found
        """
        pass

    # =========================================================================
    # Ordering Operations
    # =========================================================================

    @abstractmethod
    async def update_order(self, task_id: str, new_order: int) -> Task | None:
        """
        Update a task's order.

        Args:
            task_id: Task UUID
            new_order: New task_order value

        Returns:
            Updated task or None if not found
        """
        pass

    @abstractmethod
    async def reorder_tasks(
        self,
        project_id: str,
        status: TaskStatus,
        starting_order: int,
    ) -> int:
        """
        Increment task_order for tasks at or above starting_order.

        Used when inserting a task at a specific position.

        Args:
            project_id: Project UUID
            status: Status column to reorder
            starting_order: Order value to start incrementing from

        Returns:
            Number of tasks reordered
        """
        pass

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    @abstractmethod
    async def get_counts_by_project(self, project_id: str) -> TaskCounts:
        """
        Get task counts by status for a project.

        Args:
            project_id: Project UUID

        Returns:
            TaskCounts with counts per status
        """
        pass

    @abstractmethod
    async def get_all_project_counts(self) -> dict[str, TaskCounts]:
        """
        Get task counts for all projects.

        Returns:
            Dictionary mapping project_id to TaskCounts
        """
        pass

    @abstractmethod
    async def get_stats(self, task_id: str) -> TaskStats | None:
        """
        Get statistics for a task.

        Args:
            task_id: Task UUID

        Returns:
            TaskStats or None if task not found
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
