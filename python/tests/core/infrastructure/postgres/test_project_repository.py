"""
Tests for PostgresProjectRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import Project, ProjectStats
from src.core.infrastructure.postgres.project_repository import (
    PostgresProjectRepository,
    _get_connection_string,
)


class TestConnectionString:
    """Tests for connection string building."""

    def test_get_connection_string_from_url(self):
        """Test building connection string from POSTGRES_URL."""
        with patch.dict(os.environ, {"POSTGRES_URL": "postgresql://user:pass@host:5432/db"}):
            result = _get_connection_string()
            assert result == "postgresql://user:pass@host:5432/db"

    def test_get_connection_string_from_parts(self):
        """Test building connection string from individual variables."""
        with patch.dict(
            os.environ,
            {
                "POSTGRES_HOST": "myhost",
                "POSTGRES_PORT": "5433",
                "POSTGRES_DB": "mydb",
                "POSTGRES_USER": "myuser",
                "POSTGRES_PASSWORD": "mypass",
            },
            clear=True,
        ):
            os.environ.pop("POSTGRES_URL", None)
            result = _get_connection_string()
            assert result == "postgresql://myuser:mypass@myhost:5433/mydb"

    def test_missing_credentials_raises(self):
        """Test that missing credentials raises ValueError."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("POSTGRES_URL", None)
            os.environ.pop("POSTGRES_HOST", None)
            os.environ.pop("POSTGRES_USER", None)

            with pytest.raises(ValueError) as exc_info:
                _get_connection_string()

            assert "POSTGRES_URL" in str(exc_info.value) or "POSTGRES_HOST" in str(exc_info.value)


def create_mock_pool(mock_conn):
    """Create a properly mocked asyncpg pool with async context manager support."""
    mock_pool = AsyncMock()

    @asynccontextmanager
    async def mock_acquire():
        yield mock_conn

    mock_pool.acquire = mock_acquire
    return mock_pool


class TestCreateProject:
    """Tests for project creation."""

    @pytest.mark.asyncio
    async def test_create_project_success(self):
        """Test creating a project successfully."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "proj-123",
                "title": "Test Project",
                "description": "A test project",
                "github_repo": "https://github.com/test/repo",
                "docs": [],
                "features": [],
                "data": [],
                "pinned": False,
                "technical_sources": [],
                "business_sources": [],
                "created_at": "2025-01-01T00:00:00",
                "updated_at": "2025-01-01T00:00:00",
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        project = Project(
            title="Test Project",
            description="A test project",
            github_repo="https://github.com/test/repo",
        )

        result = await repository.create(project)

        assert result.id == "proj-123"
        assert result.title == "Test Project"
        assert result.description == "A test project"

    @pytest.mark.asyncio
    async def test_create_project_no_data_raises(self):
        """Test that create raises when no data is returned."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        project = Project(title="Test Project")

        with pytest.raises(RuntimeError) as exc_info:
            await repository.create(project)

        assert "no data returned" in str(exc_info.value).lower()


class TestGetProject:
    """Tests for getting projects."""

    @pytest.mark.asyncio
    async def test_get_by_id_found(self):
        """Test getting a project by ID when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "proj-123",
                "title": "Test Project",
                "description": "Description",
                "github_repo": None,
                "docs": [],
                "features": [],
                "data": [],
                "pinned": False,
                "technical_sources": [],
                "business_sources": [],
                "created_at": "2025-01-01T00:00:00",
                "updated_at": "2025-01-01T00:00:00",
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_by_id("proj-123")

        assert result is not None
        assert isinstance(result, Project)
        assert result.id == "proj-123"
        assert result.title == "Test Project"

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self):
        """Test getting a project by ID when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_by_id("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_all_returns_list(self):
        """Test getting all projects returns a list."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": "proj-1",
                    "title": "Project 1",
                    "description": None,
                    "github_repo": None,
                    "docs": [],
                    "features": [],
                    "data": [],
                    "pinned": False,
                    "technical_sources": [],
                    "business_sources": [],
                    "created_at": "2025-01-01T00:00:00",
                    "updated_at": "2025-01-01T00:00:00",
                },
                {
                    "id": "proj-2",
                    "title": "Project 2",
                    "description": "Desc",
                    "github_repo": None,
                    "docs": [{"id": "doc-1"}],
                    "features": [],
                    "data": [],
                    "pinned": True,
                    "technical_sources": [],
                    "business_sources": [],
                    "created_at": "2025-01-02T00:00:00",
                    "updated_at": "2025-01-02T00:00:00",
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_all()

        assert len(results) == 2
        assert all(isinstance(p, Project) for p in results)
        assert results[0].title == "Project 1"
        assert results[1].pinned is True


class TestUpdateProject:
    """Tests for updating projects."""

    @pytest.mark.asyncio
    async def test_update_success(self):
        """Test updating a project successfully."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "proj-123",
                "title": "Updated Title",
                "description": "Updated desc",
                "github_repo": None,
                "docs": [],
                "features": [],
                "data": [],
                "pinned": False,
                "technical_sources": [],
                "business_sources": [],
                "created_at": "2025-01-01T00:00:00",
                "updated_at": "2025-01-02T00:00:00",
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.update("proj-123", {"title": "Updated Title", "description": "Updated desc"})

        assert result is not None
        assert result.title == "Updated Title"
        assert result.description == "Updated desc"

    @pytest.mark.asyncio
    async def test_update_not_found(self):
        """Test updating a non-existent project returns None."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.update("nonexistent", {"title": "New"})

        assert result is None


class TestDeleteProject:
    """Tests for deleting projects."""

    @pytest.mark.asyncio
    async def test_delete_success(self):
        """Test deleting a project successfully."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": "proj-123"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete("proj-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_delete_not_found(self):
        """Test deleting a non-existent project returns False."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete("nonexistent")

        assert result is False


class TestSearchProject:
    """Tests for searching projects."""

    @pytest.mark.asyncio
    async def test_search_returns_matching(self):
        """Test searching projects returns matching results."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": "proj-1",
                    "title": "Auth System",
                    "description": "Authentication",
                    "github_repo": None,
                    "docs": [],
                    "features": [],
                    "data": [],
                    "pinned": False,
                    "technical_sources": [],
                    "business_sources": [],
                    "created_at": "2025-01-01T00:00:00",
                    "updated_at": "2025-01-01T00:00:00",
                }
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.search("auth")

        assert len(results) == 1
        assert results[0].title == "Auth System"


class TestProjectFeatures:
    """Tests for project features operations."""

    @pytest.mark.asyncio
    async def test_get_features_returns_list(self):
        """Test getting features returns a list."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "features": [
                    {"name": "auth", "status": "done"},
                    {"name": "api", "status": "in_progress"},
                ]
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        features = await repository.get_features("proj-123")

        assert len(features) == 2
        assert features[0]["name"] == "auth"

    @pytest.mark.asyncio
    async def test_get_features_not_found_raises(self):
        """Test getting features for non-existent project raises."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        with pytest.raises(RuntimeError) as exc_info:
            await repository.get_features("nonexistent")

        assert "not found" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_update_features_success(self):
        """Test updating features successfully."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": "proj-123"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.update_features("proj-123", [{"name": "new_feature"}])

        assert result is True


class TestProjectPinning:
    """Tests for project pinning operations."""

    @pytest.mark.asyncio
    async def test_set_pinned_true(self):
        """Test setting a project as pinned."""
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": "proj-123"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        # Mock transaction
        mock_conn.transaction = lambda: AsyncMock(__aenter__=AsyncMock(), __aexit__=AsyncMock())

        result = await repository.set_pinned("proj-123", True)

        assert result is True

    @pytest.mark.asyncio
    async def test_get_pinned_found(self):
        """Test getting the pinned project when one exists."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "proj-123",
                "title": "Pinned Project",
                "description": None,
                "github_repo": None,
                "docs": [],
                "features": [],
                "data": [],
                "pinned": True,
                "technical_sources": [],
                "business_sources": [],
                "created_at": "2025-01-01T00:00:00",
                "updated_at": "2025-01-01T00:00:00",
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_pinned()

        assert result is not None
        assert result.pinned is True

    @pytest.mark.asyncio
    async def test_get_pinned_none(self):
        """Test getting the pinned project when none exists."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_pinned()

        assert result is None


class TestProjectStats:
    """Tests for project statistics."""

    @pytest.mark.asyncio
    async def test_get_stats_returns_stats(self):
        """Test getting project stats."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "docs": [{"id": "doc-1"}, {"id": "doc-2"}],
                "features": [{"name": "feature-1"}],
                "data": [{"key": "value"}],
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        stats = await repository.get_stats("proj-123")

        assert stats is not None
        assert isinstance(stats, ProjectStats)
        assert stats.docs_count == 2
        assert stats.features_count == 1
        assert stats.has_data is True

    @pytest.mark.asyncio
    async def test_get_stats_not_found(self):
        """Test getting stats for non-existent project."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        stats = await repository.get_stats("nonexistent")

        assert stats is None


class TestProjectUtility:
    """Tests for utility operations."""

    @pytest.mark.asyncio
    async def test_count_returns_number(self):
        """Test counting projects."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=5)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count()

        assert count == 5

    @pytest.mark.asyncio
    async def test_exists_true(self):
        """Test checking if project exists when it does."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"1": 1})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.exists("proj-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_exists_false(self):
        """Test checking if project exists when it doesn't."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.exists("nonexistent")

        assert result is False

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test health check returns False on error."""
        mock_pool = AsyncMock()

        @asynccontextmanager
        async def mock_acquire():
            raise Exception("Connection failed")
            yield  # noqa: B901

        mock_pool.acquire = mock_acquire

        repository = PostgresProjectRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is False
