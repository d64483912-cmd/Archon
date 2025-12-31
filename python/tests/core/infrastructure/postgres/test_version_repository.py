"""
Tests for PostgresVersionRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import DocumentVersion
from src.core.infrastructure.postgres.version_repository import (
    PostgresVersionRepository,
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


def sample_version_row():
    """Create a sample version row."""
    return {
        "id": "ver-123",
        "project_id": "proj-456",
        "field_name": "docs",
        "version_number": 1,
        "content": {"sections": ["intro", "main"]},
        "change_summary": "Initial version",
        "change_type": "update",
        "document_id": None,
        "created_by": "system",
        "created_at": None,
    }


class TestGetVersions:
    """Tests for get_versions."""

    @pytest.mark.asyncio
    async def test_get_versions_returns_list(self):
        """Test get_versions returns DocumentVersion objects."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[sample_version_row()])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_versions("proj-456")
        assert len(result) == 1
        assert result[0].project_id == "proj-456"
        assert result[0].field_name == "docs"

    @pytest.mark.asyncio
    async def test_get_versions_with_field_filter(self):
        """Test get_versions with field_name filter."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[sample_version_row()])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_versions("proj-456", field_name="docs")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_versions_empty(self):
        """Test get_versions returns empty list when no versions."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_versions("proj-456")
        assert result == []


class TestGetVersion:
    """Tests for get_version."""

    @pytest.mark.asyncio
    async def test_get_version_found(self):
        """Test get_version returns DocumentVersion when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_version_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_version("proj-456", "docs", 1)
        assert result is not None
        assert result.version_number == 1

    @pytest.mark.asyncio
    async def test_get_version_not_found(self):
        """Test get_version returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_version("proj-456", "docs", 999)
        assert result is None


class TestGetLatestVersion:
    """Tests for get_latest_version."""

    @pytest.mark.asyncio
    async def test_get_latest_version_found(self):
        """Test get_latest_version returns DocumentVersion when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_version_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_latest_version("proj-456", "docs")
        assert result is not None
        assert result.version_number == 1

    @pytest.mark.asyncio
    async def test_get_latest_version_not_found(self):
        """Test get_latest_version returns None when no versions."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_latest_version("proj-456", "docs")
        assert result is None


class TestGetVersionById:
    """Tests for get_version_by_id."""

    @pytest.mark.asyncio
    async def test_get_version_by_id_found(self):
        """Test get_version_by_id returns DocumentVersion when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_version_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_version_by_id("ver-123")
        assert result is not None
        assert result.id == "ver-123"

    @pytest.mark.asyncio
    async def test_get_version_by_id_not_found(self):
        """Test get_version_by_id returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_version_by_id("ver-999")
        assert result is None


class TestCreateVersion:
    """Tests for create_version."""

    @pytest.mark.asyncio
    async def test_create_version_returns_id(self):
        """Test create_version returns the new version ID."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=0)  # get_next_version_number
        mock_conn.fetchrow = AsyncMock(return_value={"id": "ver-new"})

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        version = DocumentVersion(
            project_id="proj-456",
            field_name="docs",
            version_number=1,
            content={"sections": ["intro"]},
        )

        result = await repo.create_version(version)
        assert result == "ver-new"


class TestDeleteVersions:
    """Tests for delete_versions."""

    @pytest.mark.asyncio
    async def test_delete_versions_returns_count(self):
        """Test delete_versions returns deletion count."""
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock(return_value="DELETE 3")

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.delete_versions("proj-456")
        assert result == 3

    @pytest.mark.asyncio
    async def test_delete_versions_with_field_filter(self):
        """Test delete_versions with field filter."""
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock(return_value="DELETE 2")

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.delete_versions("proj-456", field_name="docs")
        assert result == 2


class TestDeleteVersion:
    """Tests for delete_version."""

    @pytest.mark.asyncio
    async def test_delete_version_returns_true(self):
        """Test delete_version returns True when deleted."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": "ver-123"})

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.delete_version("ver-123")
        assert result is True

    @pytest.mark.asyncio
    async def test_delete_version_returns_false(self):
        """Test delete_version returns False when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.delete_version("ver-999")
        assert result is False


class TestCountVersions:
    """Tests for count_versions."""

    @pytest.mark.asyncio
    async def test_count_versions_all(self):
        """Test count_versions returns count for project."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=5)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.count_versions("proj-456")
        assert result == 5

    @pytest.mark.asyncio
    async def test_count_versions_by_field(self):
        """Test count_versions with field filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=3)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.count_versions("proj-456", field_name="docs")
        assert result == 3


class TestGetNextVersionNumber:
    """Tests for get_next_version_number."""

    @pytest.mark.asyncio
    async def test_get_next_version_number_first(self):
        """Test get_next_version_number returns 1 when no versions."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_next_version_number("proj-456", "docs")
        assert result == 1

    @pytest.mark.asyncio
    async def test_get_next_version_number_increment(self):
        """Test get_next_version_number increments max."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=5)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.get_next_version_number("proj-456", "docs")
        assert result == 6


class TestHealthCheck:
    """Tests for health_check."""

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health_check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.health_check()
        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test health_check returns False on error."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(side_effect=Exception("Connection failed"))

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresVersionRepository(pool=mock_pool)

        result = await repo.health_check()
        assert result is False
