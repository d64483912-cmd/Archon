"""
Tests for PostgresTaskRepository.

Uses mocked asyncpg pool to test all repository operations.
"""

import json
from contextlib import asynccontextmanager
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import Task, TaskCounts, TaskStats, TaskStatus
from src.core.infrastructure.postgres.task_repository import (
    PostgresTaskRepository,
    _get_connection_string,
)


# =============================================================================
# Fixtures
# =============================================================================


def create_mock_pool(mock_conn):
    """Create a properly mocked asyncpg pool with async context manager support."""
    mock_pool = AsyncMock()

    @asynccontextmanager
    async def mock_acquire():
        yield mock_conn

    mock_pool.acquire = mock_acquire
    return mock_pool


@pytest.fixture
def mock_conn():
    """Create a mock connection."""
    return AsyncMock()


@pytest.fixture
def mock_pool(mock_conn):
    """Create a mock pool with the mock connection."""
    return create_mock_pool(mock_conn)


@pytest.fixture
def repository(mock_pool):
    """Create repository instance with mocked pool."""
    return PostgresTaskRepository(pool=mock_pool)


def create_sample_task_row(
    task_id: str = "task-123",
    project_id: str = "project-456",
    title: str = "Test Task",
    status: str = "todo",
    **kwargs
) -> dict:
    """Create a sample task row for testing."""
    now = datetime.now().isoformat()
    return {
        "id": task_id,
        "project_id": project_id,
        "parent_task_id": None,
        "title": title,
        "description": kwargs.get("description", "Test description"),
        "status": status,
        "assignee": kwargs.get("assignee", "User"),
        "task_order": kwargs.get("task_order", 0),
        "priority": kwargs.get("priority", "medium"),
        "feature": kwargs.get("feature"),
        "sources": kwargs.get("sources", []),
        "code_examples": kwargs.get("code_examples", []),
        "archived": kwargs.get("archived", False),
        "archived_at": kwargs.get("archived_at"),
        "archived_by": kwargs.get("archived_by"),
        "created_at": kwargs.get("created_at", now),
        "updated_at": kwargs.get("updated_at", now),
    }


# =============================================================================
# Connection String Tests
# =============================================================================


class TestConnectionString:
    """Tests for _get_connection_string function."""

    def test_uses_postgres_url_when_available(self):
        """Should use POSTGRES_URL directly when set."""
        with patch.dict(
            "os.environ",
            {"POSTGRES_URL": "postgresql://user:pass@host:5432/db"},
            clear=True,
        ):
            result = _get_connection_string()
            assert result == "postgresql://user:pass@host:5432/db"

    def test_builds_connection_string_from_components(self):
        """Should build connection string from individual env vars."""
        with patch.dict(
            "os.environ",
            {
                "POSTGRES_HOST": "localhost",
                "POSTGRES_PORT": "5433",
                "POSTGRES_DB": "testdb",
                "POSTGRES_USER": "testuser",
                "POSTGRES_PASSWORD": "testpass",
            },
            clear=True,
        ):
            result = _get_connection_string()
            assert result == "postgresql://testuser:testpass@localhost:5433/testdb"

    def test_uses_default_port_and_db(self):
        """Should use default port 5432 and db postgres."""
        with patch.dict(
            "os.environ",
            {
                "POSTGRES_HOST": "localhost",
                "POSTGRES_USER": "user",
                "POSTGRES_PASSWORD": "pass",
            },
            clear=True,
        ):
            result = _get_connection_string()
            assert result == "postgresql://user:pass@localhost:5432/postgres"

    def test_raises_without_required_vars(self):
        """Should raise ValueError without required env vars."""
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="PostgreSQL connection requires"):
                _get_connection_string()


# =============================================================================
# Create Tests
# =============================================================================


class TestCreateTask:
    """Tests for create method."""

    @pytest.mark.asyncio
    async def test_creates_task_successfully(self, repository, mock_conn):
        """Should create a task and return the created entity."""
        task = Task(
            project_id="project-456",
            title="New Task",
            description="Task description",
            status=TaskStatus.TODO,
        )

        expected_row = create_sample_task_row(
            task_id="task-new",
            project_id="project-456",
            title="New Task",
            description="Task description",
        )
        mock_conn.fetchrow.return_value = expected_row

        result = await repository.create(task)

        assert result.id == "task-new"
        assert result.project_id == "project-456"
        assert result.title == "New Task"
        mock_conn.fetchrow.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_on_create_failure(self, repository, mock_conn):
        """Should raise RuntimeError when create returns no data."""
        task = Task(
            project_id="project-456",
            title="New Task",
        )
        mock_conn.fetchrow.return_value = None

        with pytest.raises(RuntimeError, match="Failed to create task"):
            await repository.create(task)


# =============================================================================
# Get Tests
# =============================================================================


class TestGetTask:
    """Tests for get_by_id method."""

    @pytest.mark.asyncio
    async def test_returns_task_when_found(self, repository, mock_conn):
        """Should return Task when ID exists."""
        expected_row = create_sample_task_row()
        mock_conn.fetchrow.return_value = expected_row

        result = await repository.get_by_id("task-123")

        assert result is not None
        assert result.id == "task-123"
        assert result.title == "Test Task"

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self, repository, mock_conn):
        """Should return None when task not found."""
        mock_conn.fetchrow.return_value = None

        result = await repository.get_by_id("nonexistent")

        assert result is None


class TestGetAllTasks:
    """Tests for get_all method."""

    @pytest.mark.asyncio
    async def test_returns_all_tasks(self, repository, mock_conn):
        """Should return all non-archived, non-done tasks."""
        rows = [
            create_sample_task_row(task_id="task-1", title="Task 1"),
            create_sample_task_row(task_id="task-2", title="Task 2"),
        ]
        mock_conn.fetch.return_value = rows

        result = await repository.get_all()

        assert len(result) == 2
        assert result[0].title == "Task 1"
        assert result[1].title == "Task 2"

    @pytest.mark.asyncio
    async def test_excludes_large_fields_when_requested(self, repository, mock_conn):
        """Should clear sources and code_examples when exclude_large_fields=True."""
        rows = [
            create_sample_task_row(
                task_id="task-1",
                sources=[{"url": "http://example.com"}],
                code_examples=[{"code": "print()"}],
            )
        ]
        mock_conn.fetch.return_value = rows

        result = await repository.get_all(exclude_large_fields=True)

        assert len(result) == 1
        assert result[0].sources == []
        assert result[0].code_examples == []


class TestGetByProject:
    """Tests for get_by_project method."""

    @pytest.mark.asyncio
    async def test_returns_tasks_for_project(self, repository, mock_conn):
        """Should return tasks filtered by project_id."""
        rows = [
            create_sample_task_row(task_id="task-1", project_id="project-456"),
            create_sample_task_row(task_id="task-2", project_id="project-456"),
        ]
        mock_conn.fetch.return_value = rows

        result = await repository.get_by_project("project-456")

        assert len(result) == 2
        assert all(t.project_id == "project-456" for t in result)

    @pytest.mark.asyncio
    async def test_respects_include_closed_flag(self, repository, mock_conn):
        """Should include closed tasks when include_closed=True."""
        rows = [
            create_sample_task_row(task_id="task-1", status="done"),
        ]
        mock_conn.fetch.return_value = rows

        result = await repository.get_by_project("project-456", include_closed=True)

        assert len(result) == 1


class TestGetByStatus:
    """Tests for get_by_status method."""

    @pytest.mark.asyncio
    async def test_returns_tasks_by_status(self, repository, mock_conn):
        """Should return tasks filtered by status."""
        rows = [
            create_sample_task_row(task_id="task-1", status="doing"),
            create_sample_task_row(task_id="task-2", status="doing"),
        ]
        mock_conn.fetch.return_value = rows

        result = await repository.get_by_status(TaskStatus.DOING)

        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_filters_by_project_when_provided(self, repository, mock_conn):
        """Should filter by both status and project_id."""
        rows = [create_sample_task_row(task_id="task-1", status="todo")]
        mock_conn.fetch.return_value = rows

        result = await repository.get_by_status(TaskStatus.TODO, project_id="project-456")

        assert len(result) == 1
        mock_conn.fetch.assert_called_once()


# =============================================================================
# Update Tests
# =============================================================================


class TestUpdateTask:
    """Tests for update method."""

    @pytest.mark.asyncio
    async def test_updates_task_successfully(self, repository, mock_conn):
        """Should update task and return updated entity."""
        updated_row = create_sample_task_row(
            task_id="task-123",
            title="Updated Title",
            description="Updated description",
        )
        mock_conn.fetchrow.return_value = updated_row

        result = await repository.update("task-123", {"title": "Updated Title"})

        assert result is not None
        assert result.title == "Updated Title"

    @pytest.mark.asyncio
    async def test_returns_none_when_task_not_found(self, repository, mock_conn):
        """Should return None when updating nonexistent task."""
        mock_conn.fetchrow.return_value = None

        result = await repository.update("nonexistent", {"title": "New Title"})

        assert result is None

    @pytest.mark.asyncio
    async def test_filters_disallowed_fields(self, repository, mock_conn):
        """Should only update allowed fields."""
        mock_conn.fetchrow.return_value = create_sample_task_row()

        await repository.update(
            "task-123", {"title": "New", "id": "hack", "project_id": "hack"}
        )

        call_args = mock_conn.fetchrow.call_args
        query = call_args[0][0]
        # title should be in SET clause, but id and project_id should not
        assert "title = $1" in query
        # Only title and updated_at should be in SET clause
        # id and project_id are disallowed and should be filtered out
        set_clause = query.split("SET")[1].split("WHERE")[0]
        assert "id =" not in set_clause
        assert "project_id =" not in set_clause


# =============================================================================
# Delete Tests
# =============================================================================


class TestDeleteTask:
    """Tests for delete method."""

    @pytest.mark.asyncio
    async def test_deletes_task_successfully(self, repository, mock_conn):
        """Should return True when task is deleted."""
        mock_conn.fetchrow.return_value = {"id": "task-123"}

        result = await repository.delete("task-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_returns_false_when_task_not_found(self, repository, mock_conn):
        """Should return False when task doesn't exist."""
        mock_conn.fetchrow.return_value = None

        result = await repository.delete("nonexistent")

        assert result is False


# =============================================================================
# Search Tests
# =============================================================================


class TestSearchTasks:
    """Tests for search method."""

    @pytest.mark.asyncio
    async def test_searches_by_title_description_feature(self, repository, mock_conn):
        """Should search in title, description, and feature fields."""
        rows = [create_sample_task_row(task_id="task-1", title="Authentication")]
        mock_conn.fetch.return_value = rows

        result = await repository.search("auth")

        assert len(result) == 1
        call_args = mock_conn.fetch.call_args
        query = call_args[0][0]
        assert "ILIKE" in query

    @pytest.mark.asyncio
    async def test_respects_limit(self, repository, mock_conn):
        """Should apply limit to search results."""
        mock_conn.fetch.return_value = []

        await repository.search("query", limit=10)

        call_args = mock_conn.fetch.call_args
        query = call_args[0][0]
        assert "LIMIT" in query

    @pytest.mark.asyncio
    async def test_filters_by_project(self, repository, mock_conn):
        """Should filter by project_id when provided."""
        mock_conn.fetch.return_value = []

        await repository.search("query", project_id="project-456")

        call_args = mock_conn.fetch.call_args
        query = call_args[0][0]
        assert "project_id" in query


# =============================================================================
# Status Operations Tests
# =============================================================================


class TestStatusOperations:
    """Tests for status-related operations."""

    @pytest.mark.asyncio
    async def test_update_status(self, repository, mock_conn):
        """Should update task status."""
        updated_row = create_sample_task_row(task_id="task-123", status="doing")
        mock_conn.fetchrow.return_value = updated_row

        result = await repository.update_status("task-123", TaskStatus.DOING)

        assert result is not None
        assert result.status == "doing"

    @pytest.mark.asyncio
    async def test_archive_task(self, repository, mock_conn):
        """Should archive task with metadata."""
        archived_row = create_sample_task_row(
            task_id="task-123",
            archived=True,
            archived_by="user",
        )
        mock_conn.fetchrow.return_value = archived_row

        result = await repository.archive("task-123", archived_by="user")

        assert result is not None
        assert result.archived is True

    @pytest.mark.asyncio
    async def test_unarchive_task(self, repository, mock_conn):
        """Should unarchive task."""
        unarchived_row = create_sample_task_row(
            task_id="task-123",
            archived=False,
            archived_at=None,
            archived_by=None,
        )
        mock_conn.fetchrow.return_value = unarchived_row

        result = await repository.unarchive("task-123")

        assert result is not None
        assert result.archived is False


# =============================================================================
# Ordering Operations Tests
# =============================================================================


class TestOrderingOperations:
    """Tests for task ordering operations."""

    @pytest.mark.asyncio
    async def test_update_order(self, repository, mock_conn):
        """Should update task order."""
        updated_row = create_sample_task_row(task_id="task-123", task_order=5)
        mock_conn.fetchrow.return_value = updated_row

        result = await repository.update_order("task-123", 5)

        assert result is not None
        assert result.task_order == 5

    @pytest.mark.asyncio
    async def test_reorder_tasks(self, repository, mock_conn):
        """Should increment task_order for affected tasks."""
        # Return 3 task IDs as affected
        mock_conn.fetch.return_value = [
            {"id": "task-1"},
            {"id": "task-2"},
            {"id": "task-3"},
        ]

        result = await repository.reorder_tasks(
            project_id="project-456",
            status=TaskStatus.TODO,
            starting_order=2,
        )

        assert result == 3


# =============================================================================
# Statistics Operations Tests
# =============================================================================


class TestStatisticsOperations:
    """Tests for statistics operations."""

    @pytest.mark.asyncio
    async def test_get_counts_by_project(self, repository, mock_conn):
        """Should return task counts by status for a project."""
        mock_conn.fetch.return_value = [
            {"status": "todo", "count": 5},
            {"status": "doing", "count": 2},
            {"status": "review", "count": 1},
            {"status": "done", "count": 10},
        ]

        result = await repository.get_counts_by_project("project-456")

        assert isinstance(result, TaskCounts)
        assert result.todo == 5
        assert result.doing == 2
        assert result.review == 1
        assert result.done == 10

    @pytest.mark.asyncio
    async def test_get_all_project_counts(self, repository, mock_conn):
        """Should return task counts for all projects."""
        mock_conn.fetch.return_value = [
            {"project_id": "project-1", "status": "todo", "count": 3},
            {"project_id": "project-1", "status": "doing", "count": 1},
            {"project_id": "project-2", "status": "todo", "count": 5},
            {"project_id": "project-2", "status": "done", "count": 8},
        ]

        result = await repository.get_all_project_counts()

        assert "project-1" in result
        assert "project-2" in result
        assert result["project-1"].todo == 3
        assert result["project-1"].doing == 1
        assert result["project-2"].todo == 5
        assert result["project-2"].done == 8

    @pytest.mark.asyncio
    async def test_get_stats(self, repository, mock_conn):
        """Should return task statistics."""
        mock_conn.fetchrow.return_value = {
            "sources": [{"url": "http://a.com"}, {"url": "http://b.com"}],
            "code_examples": [{"code": "print()"}],
        }

        result = await repository.get_stats("task-123")

        assert isinstance(result, TaskStats)
        assert result.sources_count == 2
        assert result.code_examples_count == 1

    @pytest.mark.asyncio
    async def test_get_stats_returns_none_when_not_found(self, repository, mock_conn):
        """Should return None when task not found."""
        mock_conn.fetchrow.return_value = None

        result = await repository.get_stats("nonexistent")

        assert result is None


# =============================================================================
# Utility Operations Tests
# =============================================================================


class TestUtilityOperations:
    """Tests for utility operations."""

    @pytest.mark.asyncio
    async def test_count_all_tasks(self, repository, mock_conn):
        """Should return total task count."""
        mock_conn.fetchval.return_value = 42

        result = await repository.count()

        assert result == 42

    @pytest.mark.asyncio
    async def test_count_by_project(self, repository, mock_conn):
        """Should return task count for specific project."""
        mock_conn.fetchval.return_value = 10

        result = await repository.count(project_id="project-456")

        assert result == 10

    @pytest.mark.asyncio
    async def test_count_returns_zero_when_none(self, repository, mock_conn):
        """Should return 0 when count returns None."""
        mock_conn.fetchval.return_value = None

        result = await repository.count()

        assert result == 0

    @pytest.mark.asyncio
    async def test_exists_returns_true_when_found(self, repository, mock_conn):
        """Should return True when task exists."""
        mock_conn.fetchrow.return_value = {"1": 1}

        result = await repository.exists("task-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_exists_returns_false_when_not_found(self, repository, mock_conn):
        """Should return False when task doesn't exist."""
        mock_conn.fetchrow.return_value = None

        result = await repository.exists("nonexistent")

        assert result is False

    @pytest.mark.asyncio
    async def test_health_check_returns_true_when_healthy(self, repository, mock_conn):
        """Should return True when database is accessible."""
        mock_conn.fetchval.return_value = 1

        result = await repository.health_check()

        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_returns_false_on_error(self, repository, mock_conn):
        """Should return False when database check fails."""
        mock_conn.fetchval.side_effect = Exception("Connection failed")

        result = await repository.health_check()

        assert result is False


# =============================================================================
# Row to Model Conversion Tests
# =============================================================================


class TestRowToTask:
    """Tests for _row_to_task helper method."""

    def test_converts_complete_row(self, repository):
        """Should convert complete row to Task model."""
        row = create_sample_task_row(
            task_id="task-123",
            project_id="project-456",
            title="Test Task",
            status="doing",
            priority="high",
            feature="auth",
        )

        result = repository._row_to_task(row)

        assert result.id == "task-123"
        assert result.project_id == "project-456"
        assert result.title == "Test Task"
        assert result.status == "doing"
        assert result.priority == "high"
        assert result.feature == "auth"

    def test_handles_missing_optional_values(self, repository):
        """Should use defaults for missing optional values in row."""
        # When database doesn't have values, row.get() returns defaults
        row = {
            "id": "task-123",
            "project_id": "project-456",
            # Omit parent_task_id - will use default
            "title": "Test",
            # Omit description - will use default
            "status": "todo",
            # Omit assignee - will use default
            # Omit task_order - will use default
            # Omit priority - will use default
            # Omit feature - will use default
            # Omit sources - will use default
            # Omit code_examples - will use default
            # Omit archived - will use default
        }

        result = repository._row_to_task(row)

        assert result.id == "task-123"
        assert result.description == ""
        assert result.assignee == "User"
        assert result.task_order == 0
        assert result.priority == "medium"
        assert result.sources == []
        assert result.code_examples == []
        assert result.archived is False

    def test_handles_empty_id(self, repository):
        """Should handle empty id gracefully."""
        row = create_sample_task_row()
        row["id"] = None

        result = repository._row_to_task(row)

        assert result.id is None
