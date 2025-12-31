"""
Tests for PostgresSourceRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import Source
from src.core.infrastructure.postgres.source_repository import (
    PostgresSourceRepository,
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


class TestGetAllSources:
    """Tests for get_all_sources."""

    @pytest.mark.asyncio
    async def test_get_all_sources_returns_list(self):
        """Test get_all_sources returns Source objects."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "source_id": "src-123",
                    "source_url": "https://example.com",
                    "source_display_name": "Example",
                    "title": "Example Source",
                    "summary": "Test summary",
                    "metadata": {"knowledge_type": "technical"},
                    "total_word_count": 1000,
                    "update_frequency": 7,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                },
                {
                    "source_id": "src-456",
                    "source_url": "https://other.com",
                    "source_display_name": "Other",
                    "title": "Other Source",
                    "summary": "Other summary",
                    "metadata": {},
                    "total_word_count": 500,
                    "update_frequency": 14,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_all_sources()

        assert len(results) == 2
        assert all(isinstance(s, Source) for s in results)
        assert results[0].source_id == "src-123"
        assert results[1].source_id == "src-456"

    @pytest.mark.asyncio
    async def test_get_all_sources_empty(self):
        """Test get_all_sources with no results."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_all_sources()

        assert results == []


class TestGetSourceById:
    """Tests for get_source_by_id."""

    @pytest.mark.asyncio
    async def test_get_source_by_id_found(self):
        """Test get_source_by_id returns source when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "source_id": "src-123",
                "source_url": "https://example.com",
                "source_display_name": "Example",
                "title": "Example Source",
                "summary": "Test summary",
                "metadata": {"knowledge_type": "technical"},
                "total_word_count": 1000,
                "update_frequency": 7,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_source_by_id("src-123")

        assert result is not None
        assert isinstance(result, Source)
        assert result.source_id == "src-123"
        assert result.title == "Example Source"

    @pytest.mark.asyncio
    async def test_get_source_by_id_not_found(self):
        """Test get_source_by_id returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_source_by_id("nonexistent")

        assert result is None


class TestGetSourcesByIds:
    """Tests for get_sources_by_ids."""

    @pytest.mark.asyncio
    async def test_get_sources_by_ids_returns_list(self):
        """Test get_sources_by_ids returns matching sources."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "source_id": "src-123",
                    "source_url": "https://example.com",
                    "source_display_name": "Example",
                    "title": "Example Source",
                    "summary": "Test summary",
                    "metadata": {},
                    "total_word_count": 1000,
                    "update_frequency": 7,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_sources_by_ids(["src-123", "src-456"])

        assert len(results) == 1
        assert results[0].source_id == "src-123"

    @pytest.mark.asyncio
    async def test_get_sources_by_ids_empty_list(self):
        """Test get_sources_by_ids with empty list."""
        mock_pool = AsyncMock()
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_sources_by_ids([])

        assert results == []


class TestGetSourceByUrl:
    """Tests for get_source_by_url."""

    @pytest.mark.asyncio
    async def test_get_source_by_url_found(self):
        """Test get_source_by_url returns source when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "source_id": "src-123",
                "source_url": "https://example.com",
                "source_display_name": "Example",
                "title": "Example Source",
                "summary": "Test summary",
                "metadata": {},
                "total_word_count": 1000,
                "update_frequency": 7,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_source_by_url("https://example.com")

        assert result is not None
        assert result.source_url == "https://example.com"

    @pytest.mark.asyncio
    async def test_get_source_by_url_not_found(self):
        """Test get_source_by_url returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_source_by_url("https://notfound.com")

        assert result is None


class TestSearchSources:
    """Tests for search_sources."""

    @pytest.mark.asyncio
    async def test_search_sources_with_query(self):
        """Test search_sources with text query."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "source_id": "src-123",
                    "source_url": "https://example.com",
                    "source_display_name": "Example",
                    "title": "Python Documentation",
                    "summary": "Python docs",
                    "metadata": {"knowledge_type": "technical"},
                    "total_word_count": 1000,
                    "update_frequency": 7,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.search_sources(query="python")

        assert len(results) == 1
        assert results[0].title == "Python Documentation"

    @pytest.mark.asyncio
    async def test_search_sources_with_knowledge_type(self):
        """Test search_sources with knowledge_type filter."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "source_id": "src-123",
                    "source_url": "https://example.com",
                    "source_display_name": "Example",
                    "title": "API Reference",
                    "summary": "API docs",
                    "metadata": {"knowledge_type": "api"},
                    "total_word_count": 500,
                    "update_frequency": 7,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.search_sources(knowledge_type="api")

        assert len(results) == 1


class TestCreateSource:
    """Tests for create_source."""

    @pytest.mark.asyncio
    async def test_create_source_returns_id(self):
        """Test create_source returns the source_id."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"source_id": "src-new"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        source = Source(
            source_id="src-new",
            title="New Source",
            summary="New summary",
        )

        result = await repository.create_source(source)

        assert result == "src-new"


class TestUpsertSource:
    """Tests for upsert_source."""

    @pytest.mark.asyncio
    async def test_upsert_source_returns_id(self):
        """Test upsert_source returns the source_id."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"source_id": "src-upsert"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        source = Source(
            source_id="src-upsert",
            title="Upserted Source",
            summary="Upserted summary",
        )

        result = await repository.upsert_source(source)

        assert result == "src-upsert"


class TestUpdateSource:
    """Tests for update_source."""

    @pytest.mark.asyncio
    async def test_update_source_returns_updated(self):
        """Test update_source returns updated source."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "source_id": "src-123",
                "source_url": "https://example.com",
                "source_display_name": "Updated Name",
                "title": "Updated Title",
                "summary": "Updated summary",
                "metadata": {},
                "total_word_count": 2000,
                "update_frequency": 7,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.update_source("src-123", {"title": "Updated Title"})

        assert result is not None
        assert result.title == "Updated Title"

    @pytest.mark.asyncio
    async def test_update_source_not_found(self):
        """Test update_source returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.update_source("nonexistent", {"title": "New Title"})

        assert result is None


class TestDeleteSource:
    """Tests for delete_source."""

    @pytest.mark.asyncio
    async def test_delete_source_returns_true(self):
        """Test delete_source returns True when deleted."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value="src-123")

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete_source("src-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_delete_source_returns_false(self):
        """Test delete_source returns False when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete_source("nonexistent")

        assert result is False


class TestCountSources:
    """Tests for count_sources."""

    @pytest.mark.asyncio
    async def test_count_sources(self):
        """Test count_sources returns correct count."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=42)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count_sources()

        assert count == 42

    @pytest.mark.asyncio
    async def test_count_sources_with_filter(self):
        """Test count_sources with knowledge_type filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=10)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count_sources(knowledge_type="technical")

        assert count == 10


class TestGetSourceStatistics:
    """Tests for get_source_statistics."""

    @pytest.mark.asyncio
    async def test_get_source_statistics(self):
        """Test get_source_statistics returns stats dict."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "source_id": "src-123",
                "source_url": "https://example.com",
                "source_display_name": "Example",
                "title": "Example Source",
                "summary": "Test summary",
                "metadata": {},
                "total_word_count": 1000,
                "update_frequency": 7,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        stats = await repository.get_source_statistics("src-123")

        assert stats["source_id"] == "src-123"
        assert stats["total_word_count"] == 1000


class TestHealthCheck:
    """Tests for health_check."""

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health_check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test health_check returns False on error."""
        mock_pool = AsyncMock()

        @asynccontextmanager
        async def mock_acquire():
            raise Exception("Connection failed")
            yield  # noqa: B901

        mock_pool.acquire = mock_acquire

        repository = PostgresSourceRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is False
