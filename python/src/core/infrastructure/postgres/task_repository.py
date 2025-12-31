"""
PostgresTaskRepository - PostgreSQL implementation of ITaskRepository.

Uses asyncpg for async database access.
"""

import json
import logging
import os
from datetime import datetime
from typing import Any

import asyncpg

from ...domain.interfaces import ITaskRepository
from ...domain.models import Task, TaskCounts, TaskStats, TaskStatus

logger = logging.getLogger(__name__)


def _get_connection_string() -> str:
    """Build PostgreSQL connection string from environment."""
    url = os.getenv("POSTGRES_URL")
    if url:
        return url

    host = os.getenv("POSTGRES_HOST")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "postgres")
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD", "")

    if not host or not user:
        raise ValueError(
            "PostgreSQL connection requires either POSTGRES_URL or "
            "POSTGRES_HOST and POSTGRES_USER environment variables"
        )

    return f"postgresql://{user}:{password}@{host}:{port}/{db}"


class PostgresTaskRepository(ITaskRepository):
    """
    PostgreSQL implementation of task repository.

    Table: archon_tasks
    """

    TABLE = "archon_tasks"

    def __init__(self, pool: asyncpg.Pool | None = None):
        """Initialize repository with optional connection pool."""
        self._pool = pool
        self._connection_string = _get_connection_string() if pool is None else None
        self._initialized = pool is not None

    async def _ensure_pool(self) -> asyncpg.Pool:
        """Ensure connection pool is initialized."""
        if self._pool is None:

            async def init_connection(conn):
                """Initialize each connection with type codecs."""
                await conn.set_type_codec(
                    "jsonb",
                    encoder=json.dumps,
                    decoder=json.loads,
                    schema="pg_catalog",
                    format="text",
                )

            self._pool = await asyncpg.create_pool(
                self._connection_string,
                min_size=2,
                max_size=10,
                init=init_connection,
            )
            self._initialized = True

        return self._pool

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    async def create(self, task: Task) -> Task:
        """Create a new task."""
        pool = await self._ensure_pool()
        data = task.to_insert_dict()

        columns = list(data.keys())
        placeholders = [f"${i + 1}" for i in range(len(columns))]
        values = list(data.values())

        query = f"""
            INSERT INTO {self.TABLE} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            raise RuntimeError("Failed to create task - no data returned")

        return self._row_to_task(dict(row))

    async def get_by_id(self, task_id: str) -> Task | None:
        """Get a task by ID."""
        pool = await self._ensure_pool()

        query = f"SELECT * FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, task_id)

        if not row:
            return None

        return self._row_to_task(dict(row))

    async def update(self, task_id: str, updates: dict[str, Any]) -> Task | None:
        """Update a task."""
        pool = await self._ensure_pool()

        # Filter allowed fields
        allowed_fields = [
            "title", "description", "status", "assignee",
            "task_order", "priority", "feature", "sources", "code_examples"
        ]
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields}
        filtered_updates["updated_at"] = datetime.now().isoformat()

        if not filtered_updates:
            return await self.get_by_id(task_id)

        # Build SET clause
        set_clauses = []
        values = []
        for i, (key, value) in enumerate(filtered_updates.items(), start=1):
            set_clauses.append(f"{key} = ${i}")
            values.append(value)

        values.append(task_id)

        query = f"""
            UPDATE {self.TABLE}
            SET {', '.join(set_clauses)}
            WHERE id = ${len(values)}
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)

        if not row:
            return None

        return self._row_to_task(dict(row))

    async def delete(self, task_id: str) -> bool:
        """Delete a task (hard delete)."""
        pool = await self._ensure_pool()

        query = f"DELETE FROM {self.TABLE} WHERE id = $1 RETURNING id"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, task_id)

        return row is not None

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
        pool = await self._ensure_pool()

        conditions = []
        if not include_archived:
            conditions.append("(archived IS NULL OR archived = false)")
        if not include_closed:
            conditions.append("status != 'done'")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
            SELECT * FROM {self.TABLE}
            {where_clause}
            ORDER BY task_order ASC, created_at ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        tasks = [self._row_to_task(dict(row)) for row in rows]

        if exclude_large_fields:
            for task in tasks:
                task.sources = []
                task.code_examples = []

        return tasks

    async def get_by_project(
        self,
        project_id: str,
        include_archived: bool = False,
        include_closed: bool = False,
        exclude_large_fields: bool = False,
    ) -> list[Task]:
        """Get tasks for a specific project."""
        pool = await self._ensure_pool()

        conditions = ["project_id = $1"]
        if not include_archived:
            conditions.append("(archived IS NULL OR archived = false)")
        if not include_closed:
            conditions.append("status != 'done'")

        where_clause = f"WHERE {' AND '.join(conditions)}"

        query = f"""
            SELECT * FROM {self.TABLE}
            {where_clause}
            ORDER BY task_order ASC, created_at ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, project_id)

        tasks = [self._row_to_task(dict(row)) for row in rows]

        if exclude_large_fields:
            for task in tasks:
                task.sources = []
                task.code_examples = []

        return tasks

    async def get_by_status(
        self,
        status: TaskStatus,
        project_id: str | None = None,
        include_archived: bool = False,
    ) -> list[Task]:
        """Get tasks by status."""
        pool = await self._ensure_pool()

        status_value = status.value if isinstance(status, TaskStatus) else status

        conditions = ["status = $1"]
        params = [status_value]

        if project_id:
            conditions.append(f"project_id = ${len(params) + 1}")
            params.append(project_id)

        if not include_archived:
            conditions.append("(archived IS NULL OR archived = false)")

        where_clause = f"WHERE {' AND '.join(conditions)}"

        query = f"""
            SELECT * FROM {self.TABLE}
            {where_clause}
            ORDER BY task_order ASC, created_at ASC
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [self._row_to_task(dict(row)) for row in rows]

    async def search(
        self,
        query: str,
        project_id: str | None = None,
        include_archived: bool = False,
        include_closed: bool = False,
        limit: int = 50,
    ) -> list[Task]:
        """Search tasks by title, description, or feature."""
        pool = await self._ensure_pool()

        search_pattern = f"%{query}%"
        conditions = ["(title ILIKE $1 OR description ILIKE $1 OR feature ILIKE $1)"]
        params: list[Any] = [search_pattern]

        if project_id:
            conditions.append(f"project_id = ${len(params) + 1}")
            params.append(project_id)

        if not include_archived:
            conditions.append("(archived IS NULL OR archived = false)")

        if not include_closed:
            conditions.append("status != 'done'")

        params.append(limit)

        where_clause = f"WHERE {' AND '.join(conditions)}"

        sql = f"""
            SELECT * FROM {self.TABLE}
            {where_clause}
            ORDER BY task_order ASC, created_at ASC
            LIMIT ${len(params)}
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

        return [self._row_to_task(dict(row)) for row in rows]

    async def count(self, project_id: str | None = None) -> int:
        """Count tasks."""
        pool = await self._ensure_pool()

        if project_id:
            query = f"SELECT COUNT(*) FROM {self.TABLE} WHERE project_id = $1"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query, project_id)
        else:
            query = f"SELECT COUNT(*) FROM {self.TABLE}"
            async with pool.acquire() as conn:
                count = await conn.fetchval(query)

        return count or 0

    async def exists(self, task_id: str) -> bool:
        """Check if a task exists."""
        pool = await self._ensure_pool()

        query = f"SELECT 1 FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, task_id)

        return row is not None

    # =========================================================================
    # Status Operations
    # =========================================================================

    async def update_status(self, task_id: str, status: TaskStatus) -> Task | None:
        """Update a task's status."""
        status_value = status.value if isinstance(status, TaskStatus) else status
        return await self.update(task_id, {"status": status_value})

    async def archive(self, task_id: str, archived_by: str = "system") -> Task | None:
        """Archive a task (soft delete)."""
        pool = await self._ensure_pool()

        query = f"""
            UPDATE {self.TABLE}
            SET archived = true,
                archived_at = $1,
                archived_by = $2,
                updated_at = $1
            WHERE id = $3
            RETURNING *
        """

        now = datetime.now().isoformat()

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, now, archived_by, task_id)

        if not row:
            return None

        return self._row_to_task(dict(row))

    async def unarchive(self, task_id: str) -> Task | None:
        """Unarchive a task."""
        pool = await self._ensure_pool()

        query = f"""
            UPDATE {self.TABLE}
            SET archived = false,
                archived_at = NULL,
                archived_by = NULL,
                updated_at = $1
            WHERE id = $2
            RETURNING *
        """

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, datetime.now().isoformat(), task_id)

        if not row:
            return None

        return self._row_to_task(dict(row))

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
        pool = await self._ensure_pool()

        status_value = status.value if isinstance(status, TaskStatus) else status

        query = f"""
            UPDATE {self.TABLE}
            SET task_order = task_order + 1,
                updated_at = $1
            WHERE project_id = $2
              AND status = $3
              AND task_order >= $4
            RETURNING id
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(
                query,
                datetime.now().isoformat(),
                project_id,
                status_value,
                starting_order
            )

        return len(rows)

    # =========================================================================
    # Statistics Operations
    # =========================================================================

    async def get_counts_by_project(self, project_id: str) -> TaskCounts:
        """Get task counts by status for a project."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT status, COUNT(*) as count
            FROM {self.TABLE}
            WHERE project_id = $1
              AND (archived IS NULL OR archived = false)
            GROUP BY status
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, project_id)

        counts = TaskCounts()
        for row in rows:
            status = row["status"]
            count = row["count"]
            if status == "todo":
                counts.todo = count
            elif status == "doing":
                counts.doing = count
            elif status == "review":
                counts.review = count
            elif status == "done":
                counts.done = count

        return counts

    async def get_all_project_counts(self) -> dict[str, TaskCounts]:
        """Get task counts for all projects."""
        pool = await self._ensure_pool()

        query = f"""
            SELECT project_id, status, COUNT(*) as count
            FROM {self.TABLE}
            WHERE (archived IS NULL OR archived = false)
            GROUP BY project_id, status
        """

        async with pool.acquire() as conn:
            rows = await conn.fetch(query)

        result: dict[str, TaskCounts] = {}
        for row in rows:
            project_id = str(row["project_id"])
            status = row["status"]
            count = row["count"]

            if project_id not in result:
                result[project_id] = TaskCounts()

            if status == "todo":
                result[project_id].todo = count
            elif status == "doing":
                result[project_id].doing = count
            elif status == "review":
                result[project_id].review = count
            elif status == "done":
                result[project_id].done = count

        return result

    async def get_stats(self, task_id: str) -> TaskStats | None:
        """Get statistics for a task."""
        pool = await self._ensure_pool()

        query = f"SELECT sources, code_examples FROM {self.TABLE} WHERE id = $1"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, task_id)

        if not row:
            return None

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
        """Check if PostgreSQL connection is healthy."""
        try:
            pool = await self._ensure_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False

    # =========================================================================
    # Private Helpers
    # =========================================================================

    def _row_to_task(self, row: dict[str, Any]) -> Task:
        """Convert database row to Task model."""
        return Task(
            id=str(row.get("id")) if row.get("id") else None,
            project_id=str(row.get("project_id")) if row.get("project_id") else "",
            parent_task_id=str(row.get("parent_task_id")) if row.get("parent_task_id") else None,
            title=row.get("title", ""),
            description=row.get("description", ""),
            status=row.get("status", "todo"),
            assignee=row.get("assignee", "User"),
            task_order=row.get("task_order", 0),
            priority=row.get("priority", "medium"),
            feature=row.get("feature"),
            sources=row.get("sources", []),
            code_examples=row.get("code_examples", []),
            archived=row.get("archived", False),
            archived_at=row.get("archived_at"),
            archived_by=row.get("archived_by"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )
