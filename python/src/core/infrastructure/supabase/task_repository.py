"""
SupabaseTaskRepository - Supabase implementation of ITaskRepository.

Uses the Supabase Python client for CRUD operations on archon_tasks table.
"""

import logging
import os
from datetime import datetime
from typing import Any

from supabase import Client, create_client

from ...domain.interfaces import ITaskRepository
from ...domain.models import Task, TaskCounts, TaskStats, TaskStatus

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


class SupabaseTaskRepository(ITaskRepository):
    """
    Supabase implementation of task repository.

    Uses Supabase client for CRUD operations on archon_tasks.

    Table:
        - archon_tasks: Task storage
    """

    TABLE = "archon_tasks"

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

    async def create(self, task: Task) -> Task:
        """Create a new task."""
        data = task.to_insert_dict()

        response = self._client.table(self.TABLE).insert(data).execute()

        if not response.data or len(response.data) == 0:
            raise RuntimeError(f"Failed to create task: {task.title}")

        row = response.data[0]
        return self._row_to_task(row)

    async def get_by_id(self, task_id: str) -> Task | None:
        """Get a task by ID."""
        response = (
            self._client.table(self.TABLE)
            .select("*")
            .eq("id", task_id)
            .single()
            .execute()
        )

        if not response.data:
            return None

        return self._row_to_task(response.data)

    async def update(self, task_id: str, updates: dict[str, Any]) -> Task | None:
        """Update a task."""
        if not updates:
            return await self.get_by_id(task_id)

        # Add updated_at timestamp
        updates["updated_at"] = datetime.now().isoformat()

        response = (
            self._client.table(self.TABLE)
            .update(updates)
            .eq("id", task_id)
            .execute()
        )

        if not response.data or len(response.data) == 0:
            return None

        return self._row_to_task(response.data[0])

    async def delete(self, task_id: str) -> bool:
        """Delete a task (hard delete)."""
        response = (
            self._client.table(self.TABLE)
            .delete()
            .eq("id", task_id)
            .execute()
        )

        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Query Operations
    # =========================================================================

    async def get_all(
        self,
        include_archived: bool = False,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
    ) -> list[Task]:
        """Get all tasks."""
        columns = self._get_select_columns(exclude_large_fields)

        query = self._client.table(self.TABLE).select(columns)

        if not include_archived:
            query = query.eq("archived", False)

        if not include_closed:
            query = query.neq("status", "done")

        response = query.order("task_order", desc=True).order("created_at", desc=True).execute()

        return self._rows_to_tasks(response.data)

    async def get_by_project(
        self,
        project_id: str,
        include_archived: bool = False,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
    ) -> list[Task]:
        """Get tasks for a specific project."""
        columns = self._get_select_columns(exclude_large_fields)

        query = self._client.table(self.TABLE).select(columns).eq("project_id", project_id)

        if not include_archived:
            query = query.eq("archived", False)

        if not include_closed:
            query = query.neq("status", "done")

        response = query.order("task_order", desc=True).order("created_at", desc=True).execute()

        return self._rows_to_tasks(response.data)

    async def get_by_status(
        self,
        status: TaskStatus,
        project_id: str | None = None,
        include_archived: bool = False,
    ) -> list[Task]:
        """Get tasks by status."""
        status_value = status.value if isinstance(status, TaskStatus) else status

        query = self._client.table(self.TABLE).select("*").eq("status", status_value)

        if project_id:
            query = query.eq("project_id", project_id)

        if not include_archived:
            query = query.eq("archived", False)

        response = query.order("task_order", desc=True).order("created_at", desc=True).execute()

        return self._rows_to_tasks(response.data)

    async def search(
        self,
        query: str,
        project_id: str | None = None,
        include_archived: bool = False,
        include_closed: bool = False,
        limit: int = 50,
    ) -> list[Task]:
        """Search tasks by title, description, or feature."""
        base_query = (
            self._client.table(self.TABLE)
            .select("*")
            .or_(f"title.ilike.%{query}%,description.ilike.%{query}%,feature.ilike.%{query}%")
        )

        if project_id:
            base_query = base_query.eq("project_id", project_id)

        if not include_archived:
            base_query = base_query.eq("archived", False)

        if not include_closed:
            base_query = base_query.neq("status", "done")

        response = (
            base_query
            .order("task_order", desc=True)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        return self._rows_to_tasks(response.data)

    async def count(self, project_id: str | None = None) -> int:
        """Count tasks."""
        query = self._client.table(self.TABLE).select("*", count="exact")

        if project_id:
            query = query.eq("project_id", project_id)

        response = query.execute()
        return response.count or 0

    async def exists(self, task_id: str) -> bool:
        """Check if a task exists."""
        response = (
            self._client.table(self.TABLE)
            .select("id")
            .eq("id", task_id)
            .execute()
        )
        return response.data is not None and len(response.data) > 0

    # =========================================================================
    # Status Operations
    # =========================================================================

    async def update_status(self, task_id: str, status: TaskStatus) -> Task | None:
        """Update a task's status."""
        status_value = status.value if isinstance(status, TaskStatus) else status
        return await self.update(task_id, {"status": status_value})

    async def archive(self, task_id: str, archived_by: str = "system") -> Task | None:
        """Archive a task (soft delete)."""
        now = datetime.now().isoformat()
        return await self.update(
            task_id,
            {
                "archived": True,
                "archived_at": now,
                "archived_by": archived_by,
            },
        )

    async def unarchive(self, task_id: str) -> Task | None:
        """Unarchive a task."""
        return await self.update(
            task_id,
            {
                "archived": False,
                "archived_at": None,
                "archived_by": None,
            },
        )

    # =========================================================================
    # Ordering Operations
    # =========================================================================

    async def update_order(self, task_id: str, new_order: int) -> Task | None:
        """Update a task's order."""
        return await self.update(task_id, {"task_order": new_order})

    async def reorder_tasks(
        self,
        project_id: str,
        status: TaskStatus,
        starting_order: int,
    ) -> int:
        """Increment task_order for tasks at or above starting_order."""
        status_value = status.value if isinstance(status, TaskStatus) else status

        # Get tasks that need to be reordered
        response = (
            self._client.table(self.TABLE)
            .select("id,task_order")
            .eq("project_id", project_id)
            .eq("status", status_value)
            .gte("task_order", starting_order)
            .execute()
        )

        if not response.data:
            return 0

        # Update each task's order
        count = 0
        for row in response.data:
            self._client.table(self.TABLE).update(
                {"task_order": row["task_order"] + 1}
            ).eq("id", row["id"]).execute()
            count += 1

        return count

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def get_counts_by_project(self, project_id: str) -> TaskCounts:
        """Get task counts by status for a project."""
        response = (
            self._client.table(self.TABLE)
            .select("status")
            .eq("project_id", project_id)
            .eq("archived", False)
            .execute()
        )

        counts = {"todo": 0, "doing": 0, "review": 0, "done": 0}

        if response.data:
            for row in response.data:
                status = row.get("status", "todo")
                if status in counts:
                    counts[status] += 1

        return TaskCounts(**counts)

    async def get_all_project_counts(self) -> dict[str, TaskCounts]:
        """Get task counts for all projects."""
        response = (
            self._client.table(self.TABLE)
            .select("project_id,status")
            .eq("archived", False)
            .execute()
        )

        result: dict[str, dict[str, int]] = {}

        if response.data:
            for row in response.data:
                project_id = row.get("project_id")
                status = row.get("status", "todo")

                if project_id not in result:
                    result[project_id] = {"todo": 0, "doing": 0, "review": 0, "done": 0}

                if status in result[project_id]:
                    result[project_id][status] += 1

        return {pid: TaskCounts(**counts) for pid, counts in result.items()}

    async def get_stats(self, task_id: str) -> TaskStats | None:
        """Get statistics for a task."""
        response = (
            self._client.table(self.TABLE)
            .select("sources,code_examples")
            .eq("id", task_id)
            .single()
            .execute()
        )

        if not response.data:
            return None

        row = response.data
        sources = row.get("sources", [])
        code_examples = row.get("code_examples", [])

        return TaskStats(
            sources_count=len(sources) if isinstance(sources, list) else 0,
            code_examples_count=len(code_examples) if isinstance(code_examples, list) else 0,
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

    def _get_select_columns(self, exclude_large_fields: bool) -> str:
        """Get column selection based on exclusion flag."""
        if exclude_large_fields:
            return (
                "id,project_id,parent_task_id,title,description,status,"
                "assignee,task_order,priority,feature,archived,archived_at,"
                "archived_by,created_at,updated_at"
            )
        return "*"

    def _row_to_task(self, row: dict[str, Any]) -> Task:
        """Convert a database row to a Task model."""
        # Handle status enum
        status_value = row.get("status", "todo")
        try:
            status = TaskStatus(status_value)
        except ValueError:
            status = TaskStatus.TODO

        # Handle priority enum
        priority_value = row.get("priority", "medium")

        return Task(
            id=str(row.get("id")) if row.get("id") else None,
            project_id=row.get("project_id", ""),
            parent_task_id=row.get("parent_task_id"),
            title=row.get("title", ""),
            description=row.get("description", ""),
            status=status,
            assignee=row.get("assignee", "User"),
            task_order=row.get("task_order", 0),
            priority=priority_value,
            feature=row.get("feature"),
            sources=row.get("sources", []),
            code_examples=row.get("code_examples", []),
            archived=row.get("archived", False),
            archived_at=row.get("archived_at"),
            archived_by=row.get("archived_by"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def _rows_to_tasks(self, rows: list[dict[str, Any]] | None) -> list[Task]:
        """Convert multiple database rows to Task models."""
        if not rows:
            return []
        return [self._row_to_task(row) for row in rows]
