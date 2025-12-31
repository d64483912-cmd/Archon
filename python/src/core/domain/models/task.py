"""
Task model - Represents a task stored in archon_tasks.

This model represents a task with its metadata, status,
and associated sources/code examples.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TaskStatus(str, Enum):
    """Valid task statuses."""

    TODO = "todo"
    DOING = "doing"
    REVIEW = "review"
    DONE = "done"


class TaskPriority(str, Enum):
    """Valid task priorities."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Task(BaseModel):
    """
    A task entity with metadata and status.

    Attributes:
        id: Unique identifier (UUID from database)
        project_id: Foreign key to archon_projects
        parent_task_id: Optional parent task for subtasks
        title: Task title
        description: Task description
        status: Task status (todo, doing, review, done)
        assignee: Person/agent assigned to the task
        task_order: Order within the status column
        priority: Task priority level
        feature: Optional feature label for grouping
        sources: Linked knowledge sources
        code_examples: Linked code examples
        archived: Whether the task is archived (soft deleted)
        archived_at: When the task was archived
        archived_by: Who archived the task
        created_at: Timestamp when record was created
        updated_at: Timestamp when record was last updated
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        use_enum_values=True,
    )

    id: str | None = Field(default=None, description="UUID primary key")
    project_id: str = Field(..., description="Foreign key to archon_projects")
    parent_task_id: str | None = Field(default=None, description="Parent task ID for subtasks")
    title: str = Field(..., description="Task title")
    description: str = Field(default="", description="Task description")
    status: TaskStatus = Field(default=TaskStatus.TODO, description="Task status")
    assignee: str = Field(default="User", description="Assigned person/agent")
    task_order: int = Field(default=0, description="Order within status column")
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, description="Task priority")
    feature: str | None = Field(default=None, description="Feature label for grouping")
    sources: list[dict[str, Any]] = Field(default_factory=list, description="Linked sources")
    code_examples: list[dict[str, Any]] = Field(
        default_factory=list, description="Linked code examples"
    )
    archived: bool = Field(default=False, description="Whether task is archived")
    archived_at: datetime | None = Field(default=None, description="Archive timestamp")
    archived_by: str | None = Field(default=None, description="Who archived the task")
    created_at: datetime | None = Field(default=None, description="Creation timestamp")
    updated_at: datetime | None = Field(default=None, description="Last update timestamp")

    def to_insert_dict(self) -> dict[str, Any]:
        """
        Convert to dictionary for database insertion.

        Returns:
            Dictionary ready for database insertion
        """
        now = datetime.now().isoformat()

        data: dict[str, Any] = {
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "status": self.status if isinstance(self.status, str) else self.status.value,
            "assignee": self.assignee,
            "task_order": self.task_order,
            "priority": self.priority if isinstance(self.priority, str) else self.priority.value,
            "sources": self.sources,
            "code_examples": self.code_examples,
            "created_at": now,
            "updated_at": now,
        }

        if self.parent_task_id:
            data["parent_task_id"] = self.parent_task_id

        if self.feature:
            data["feature"] = self.feature

        return data

    def to_update_dict(self, fields: list[str] | None = None) -> dict[str, Any]:
        """
        Convert to dictionary for database update.

        Args:
            fields: Optional list of fields to include. If None, includes all set fields.

        Returns:
            Dictionary ready for database update
        """
        allowed_fields = [
            "title",
            "description",
            "status",
            "assignee",
            "task_order",
            "priority",
            "feature",
            "sources",
            "code_examples",
        ]

        data: dict[str, Any] = {"updated_at": datetime.now().isoformat()}

        for field in allowed_fields:
            if fields is None or field in fields:
                value = getattr(self, field, None)
                if value is not None:
                    # Handle enums
                    if isinstance(value, Enum):
                        data[field] = value.value
                    else:
                        data[field] = value

        return data


class TaskStats(BaseModel):
    """
    Statistics for a task (lightweight representation).

    Used when fetching task lists without full content.
    """

    model_config = ConfigDict(from_attributes=True)

    sources_count: int = Field(default=0, description="Number of linked sources")
    code_examples_count: int = Field(default=0, description="Number of code examples")


class TaskCounts(BaseModel):
    """
    Task counts by status for a project.
    """

    model_config = ConfigDict(from_attributes=True)

    todo: int = Field(default=0, description="Tasks in todo status")
    doing: int = Field(default=0, description="Tasks in doing status")
    review: int = Field(default=0, description="Tasks in review status")
    done: int = Field(default=0, description="Tasks in done status")

    @property
    def total(self) -> int:
        """Total number of tasks."""
        return self.todo + self.doing + self.review + self.done

    @property
    def active(self) -> int:
        """Number of active (non-done) tasks."""
        return self.todo + self.doing + self.review
