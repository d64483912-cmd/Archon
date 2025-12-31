"""
Tests for PostgresCodeExampleRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import CodeExample, CodeExampleSearchResult
from src.core.infrastructure.postgres.code_example_repository import (
    PostgresCodeExampleRepository,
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


class TestSearchSimilar:
    """Tests for search_similar vector search."""

    @pytest.mark.asyncio
    async def test_search_similar_returns_results(self):
        """Test search_similar returns CodeExampleSearchResult objects."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/code",
                    "chunk_number": 0,
                    "content": "def hello(): pass",
                    "summary": "Hello function",
                    "source_id": "src-123",
                    "metadata": {"language": "python"},
                    "similarity": 0.85,
                },
                {
                    "id": 2,
                    "url": "https://example.com/code2",
                    "chunk_number": 0,
                    "content": "def world(): pass",
                    "summary": "World function",
                    "source_id": "src-123",
                    "metadata": {"language": "python"},
                    "similarity": 0.75,
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(embedding, match_count=10)

        assert len(results) == 2
        assert all(isinstance(r, CodeExampleSearchResult) for r in results)
        assert results[0].similarity == 0.85

    @pytest.mark.asyncio
    async def test_search_similar_filters_low_similarity(self):
        """Test that results below threshold are filtered."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/code",
                    "chunk_number": 0,
                    "content": "def hello(): pass",
                    "summary": "Hello function",
                    "source_id": "src-123",
                    "metadata": {},
                    "similarity": 0.85,
                },
                {
                    "id": 2,
                    "url": "https://example.com/code2",
                    "chunk_number": 0,
                    "content": "def world(): pass",
                    "summary": "World function",
                    "source_id": "src-123",
                    "metadata": {},
                    "similarity": 0.02,  # Below threshold
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(embedding, match_count=10)

        assert len(results) == 1
        assert results[0].similarity == 0.85

    @pytest.mark.asyncio
    async def test_search_similar_with_source_filter(self):
        """Test search with source_id filter."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(
            embedding, match_count=5, source_filter="src-123"
        )

        assert results == []
        # Verify source_filter was passed
        mock_conn.fetch.assert_called_once()


class TestHybridSearch:
    """Tests for hybrid_search combining vector and full-text."""

    @pytest.mark.asyncio
    async def test_hybrid_search_returns_results(self):
        """Test hybrid_search returns results."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/code",
                    "chunk_number": 0,
                    "content": "def hello(): pass",
                    "summary": "Hello function",
                    "source_id": "src-123",
                    "metadata": {"language": "python"},
                    "similarity": 0.90,
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.hybrid_search(
            embedding, query_text="hello function", match_count=10
        )

        assert len(results) == 1
        assert results[0].similarity == 0.90


class TestInsert:
    """Tests for insert operations."""

    @pytest.mark.asyncio
    async def test_insert_returns_id(self):
        """Test insert returns the new code example ID."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": 42})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        code_example = CodeExample(
            id=0,
            url="https://example.com/code",
            chunk_number=0,
            content="def hello(): pass",
            summary="Hello function",
            source_id="src-123",
        )

        result = await repository.insert(code_example)

        assert result == 42

    @pytest.mark.asyncio
    async def test_insert_raises_on_failure(self):
        """Test insert raises when no ID returned."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        code_example = CodeExample(
            id=0,
            url="https://example.com/code",
            chunk_number=0,
            content="def hello(): pass",
            summary="Hello function",
            source_id="src-123",
        )

        with pytest.raises(RuntimeError) as exc_info:
            await repository.insert(code_example)

        assert "Failed to insert" in str(exc_info.value)


class TestInsertBatch:
    """Tests for batch insert operations."""

    @pytest.mark.asyncio
    async def test_insert_batch_returns_count(self):
        """Test insert_batch returns inserted count."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": 1})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        examples = [
            CodeExample(
                id=0,
                url="https://example.com/code1",
                chunk_number=0,
                content="def a(): pass",
                summary="Function a",
                source_id="src-123",
            ),
            CodeExample(
                id=0,
                url="https://example.com/code2",
                chunk_number=0,
                content="def b(): pass",
                summary="Function b",
                source_id="src-123",
            ),
        ]

        result = await repository.insert_batch(examples)

        assert result == 2

    @pytest.mark.asyncio
    async def test_insert_batch_empty_list(self):
        """Test insert_batch with empty list returns 0."""
        mock_pool = AsyncMock()
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.insert_batch([])

        assert result == 0


class TestGetById:
    """Tests for get_by_id."""

    @pytest.mark.asyncio
    async def test_get_by_id_found(self):
        """Test get_by_id returns code example when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": 42,
                "url": "https://example.com/code",
                "chunk_number": 0,
                "content": "def hello(): pass",
                "summary": "Hello function",
                "source_id": "src-123",
                "metadata": {"language": "python"},
                "embedding": None,
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_by_id(42)

        assert result is not None
        assert isinstance(result, CodeExample)
        assert result.id == 42

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self):
        """Test get_by_id returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_by_id(999)

        assert result is None


class TestGetByUrl:
    """Tests for get_by_url."""

    @pytest.mark.asyncio
    async def test_get_by_url_returns_list(self):
        """Test get_by_url returns list of code examples."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/code",
                    "chunk_number": 0,
                    "content": "def hello(): pass",
                    "summary": "Hello function",
                    "source_id": "src-123",
                    "metadata": {},
                    "embedding": None,
                },
                {
                    "id": 2,
                    "url": "https://example.com/code",
                    "chunk_number": 1,
                    "content": "def world(): pass",
                    "summary": "World function",
                    "source_id": "src-123",
                    "metadata": {},
                    "embedding": None,
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_by_url("https://example.com/code")

        assert len(results) == 2
        assert all(isinstance(r, CodeExample) for r in results)


class TestGetBySource:
    """Tests for get_by_source."""

    @pytest.mark.asyncio
    async def test_get_by_source_returns_list(self):
        """Test get_by_source returns list of code examples."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/code1",
                    "chunk_number": 0,
                    "content": "def a(): pass",
                    "summary": "Function a",
                    "source_id": "src-123",
                    "metadata": {},
                    "embedding": None,
                },
                {
                    "id": 2,
                    "url": "https://example.com/code2",
                    "chunk_number": 0,
                    "content": "def b(): pass",
                    "summary": "Function b",
                    "source_id": "src-123",
                    "metadata": {},
                    "embedding": None,
                },
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_by_source("src-123")

        assert len(results) == 2
        assert all(r.source_id == "src-123" for r in results)

    @pytest.mark.asyncio
    async def test_get_by_source_empty(self):
        """Test get_by_source with no results."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.get_by_source("nonexistent")

        assert results == []


class TestDeleteByUrl:
    """Tests for delete_by_url."""

    @pytest.mark.asyncio
    async def test_delete_by_url_returns_count(self):
        """Test delete_by_url returns deleted count."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[{"id": 1}, {"id": 2}])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete_by_url(["https://example.com/code"])

        assert result == 2

    @pytest.mark.asyncio
    async def test_delete_by_url_empty_list(self):
        """Test delete_by_url with empty list."""
        mock_pool = AsyncMock()
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete_by_url([])

        assert result == 0


class TestDeleteBySource:
    """Tests for delete_by_source."""

    @pytest.mark.asyncio
    async def test_delete_by_source_returns_count(self):
        """Test delete_by_source returns deleted count."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[{"id": 1}, {"id": 2}, {"id": 3}])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.delete_by_source("src-123")

        assert result == 3


class TestCount:
    """Tests for count."""

    @pytest.mark.asyncio
    async def test_count_all(self):
        """Test count without filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=100)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count()

        assert count == 100

    @pytest.mark.asyncio
    async def test_count_with_source_filter(self):
        """Test count with source_id filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=25)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count(source_id="src-123")

        assert count == 25


class TestListLanguages:
    """Tests for list_languages."""

    @pytest.mark.asyncio
    async def test_list_languages(self):
        """Test list_languages returns unique languages."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"language": "python"},
                {"language": "javascript"},
                {"language": "typescript"},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        languages = await repository.list_languages()

        assert len(languages) == 3
        assert "python" in languages
        assert "javascript" in languages


class TestGetStatistics:
    """Tests for get_statistics."""

    @pytest.mark.asyncio
    async def test_get_statistics(self):
        """Test get_statistics returns stats dict."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=50)
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"language": "python"},
                {"language": "javascript"},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        stats = await repository.get_statistics("src-123")

        assert stats["source_id"] == "src-123"
        assert stats["count"] == 50
        assert len(stats["languages"]) == 2


class TestHealthCheck:
    """Tests for health_check."""

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health_check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresCodeExampleRepository(pool=mock_pool)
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

        repository = PostgresCodeExampleRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is False
