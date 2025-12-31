"""
Tests for PostgresPageRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import CrawledPage, PageMetadata, SearchResult
from src.core.infrastructure.postgres.page_repository import (
    PostgresPageRepository,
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

    def test_get_connection_string_default_port(self):
        """Test default port is 5432."""
        with patch.dict(
            os.environ,
            {
                "POSTGRES_HOST": "myhost",
                "POSTGRES_USER": "myuser",
            },
            clear=True,
        ):
            os.environ.pop("POSTGRES_URL", None)
            os.environ.pop("POSTGRES_PORT", None)
            result = _get_connection_string()
            assert ":5432/" in result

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
    """Tests for vector similarity search."""

    @pytest.mark.asyncio
    async def test_search_similar_returns_results(self):
        """Test search_similar returns SearchResult objects."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "url": "https://example.com/page1",
                    "content": "Test content",
                    "chunk_number": 0,
                    "metadata": {},
                    "source_id": "src-123",
                    "similarity": 0.95,
                }
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(embedding, match_count=5)

        assert len(results) == 1
        assert isinstance(results[0], SearchResult)
        assert results[0].url == "https://example.com/page1"
        assert results[0].similarity == 0.95

    @pytest.mark.asyncio
    async def test_search_similar_filters_below_threshold(self):
        """Test search_similar filters results below similarity threshold."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"id": 1, "url": "https://example.com", "content": "test", "chunk_number": 0, "metadata": {}, "source_id": "src-1", "similarity": 0.03},  # Below threshold
                {"id": 2, "url": "https://example.com/2", "content": "test2", "chunk_number": 0, "metadata": {}, "source_id": "src-1", "similarity": 0.10},  # Above threshold
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(embedding)

        assert len(results) == 1
        assert results[0].similarity == 0.10

    @pytest.mark.asyncio
    async def test_search_similar_handles_error(self):
        """Test search_similar returns empty list on error."""
        mock_pool = AsyncMock()

        @asynccontextmanager
        async def mock_acquire():
            raise Exception("Connection failed")
            yield  # noqa: B901

        mock_pool.acquire = mock_acquire

        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        embedding = [0.1] * 1536
        results = await repository.search_similar(embedding)

        assert results == []


class TestChunkOperations:
    """Tests for chunk CRUD operations."""

    @pytest.mark.asyncio
    async def test_insert_chunk_returns_id(self):
        """Test insert_chunk returns the new chunk ID."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": 42})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        chunk = CrawledPage(
            source_id="src-123",
            url="https://example.com",
            content="Test content",
            chunk_number=0,
        )

        result = await repository.insert_chunk(chunk)

        assert result == "42"

    @pytest.mark.asyncio
    async def test_insert_chunks_batch_count(self):
        """Test insert_chunks_batch returns correct count."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": 1})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        chunks = [
            CrawledPage(source_id="src-1", url="https://example.com/1", content="Content 1"),
            CrawledPage(source_id="src-1", url="https://example.com/2", content="Content 2"),
        ]

        count = await repository.insert_chunks_batch(chunks)

        assert count == 2

    @pytest.mark.asyncio
    async def test_insert_chunks_batch_empty(self):
        """Test insert_chunks_batch with empty list."""
        mock_pool = AsyncMock()
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.insert_chunks_batch([])
        assert count == 0

    @pytest.mark.asyncio
    async def test_delete_chunks_by_url(self):
        """Test delete_chunks_by_url returns deleted count."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[{"id": 1}, {"id": 2}])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.delete_chunks_by_url(["https://example.com/1", "https://example.com/2"])

        assert count == 2

    @pytest.mark.asyncio
    async def test_delete_chunks_by_url_empty(self):
        """Test delete_chunks_by_url with empty list."""
        mock_pool = AsyncMock()
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.delete_chunks_by_url([])
        assert count == 0

    @pytest.mark.asyncio
    async def test_delete_chunks_by_source(self):
        """Test delete_chunks_by_source returns deleted count."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[{"id": 1}, {"id": 2}, {"id": 3}])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.delete_chunks_by_source("src-123")

        assert count == 3

    @pytest.mark.asyncio
    async def test_get_chunk_by_id_found(self):
        """Test get_chunk_by_id returns chunk when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": 1,
                "source_id": "src-123",
                "page_id": None,
                "url": "https://example.com",
                "chunk_number": 0,
                "content": "Test content",
                "metadata": {},
                "embedding_model": None,
                "embedding_dimension": None,
                "embedding": None,
                "embedding_768": None,
                "embedding_1024": None,
                "embedding_1536": None,
                "embedding_3072": None,
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_chunk_by_id("1")

        assert result is not None
        assert isinstance(result, CrawledPage)
        assert result.url == "https://example.com"

    @pytest.mark.asyncio
    async def test_get_chunk_by_id_not_found(self):
        """Test get_chunk_by_id returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_chunk_by_id("999")

        assert result is None

    @pytest.mark.asyncio
    async def test_count_chunks(self):
        """Test count_chunks returns correct count."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=42)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count_chunks()

        assert count == 42

    @pytest.mark.asyncio
    async def test_count_chunks_by_source(self):
        """Test count_chunks with source filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=10)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.count_chunks(source_id="src-123")

        assert count == 10


class TestPageOperations:
    """Tests for page CRUD operations."""

    @pytest.mark.asyncio
    async def test_upsert_page_returns_id(self):
        """Test upsert_page returns the page ID."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"id": "page-123"})

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        page = PageMetadata(
            source_id="src-123",
            url="https://example.com/page",
            full_content="Full page content here",
        )

        result = await repository.upsert_page(page)

        assert result == "page-123"

    @pytest.mark.asyncio
    async def test_upsert_pages_batch(self):
        """Test upsert_pages_batch returns url->id mapping."""
        call_count = 0

        async def mock_fetchrow(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return {"id": f"page-{call_count}"}

        mock_conn = AsyncMock()
        mock_conn.fetchrow = mock_fetchrow

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        pages = [
            PageMetadata(source_id="src-1", url="https://example.com/1", full_content="Content 1"),
            PageMetadata(source_id="src-1", url="https://example.com/2", full_content="Content 2"),
        ]

        result = await repository.upsert_pages_batch(pages)

        assert len(result) == 2
        assert "https://example.com/1" in result
        assert "https://example.com/2" in result

    @pytest.mark.asyncio
    async def test_upsert_pages_batch_empty(self):
        """Test upsert_pages_batch with empty list."""
        mock_pool = AsyncMock()
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.upsert_pages_batch([])
        assert result == {}

    @pytest.mark.asyncio
    async def test_get_page_by_url(self):
        """Test get_page_by_url returns page when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "page-123",
                "source_id": "src-123",
                "url": "https://example.com/page",
                "full_content": "Page content",
                "section_title": None,
                "section_order": 0,
                "word_count": 2,
                "char_count": 12,
                "chunk_count": 1,
                "metadata": {},
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_page_by_url("https://example.com/page")

        assert result is not None
        assert isinstance(result, PageMetadata)
        assert result.url == "https://example.com/page"

    @pytest.mark.asyncio
    async def test_get_page_by_url_not_found(self):
        """Test get_page_by_url returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_page_by_url("https://notfound.com")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_page_by_id(self):
        """Test get_page_by_id returns page when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(
            return_value={
                "id": "page-123",
                "source_id": "src-123",
                "url": "https://example.com/page",
                "full_content": "Page content",
                "section_title": None,
                "section_order": 0,
                "word_count": 2,
                "char_count": 12,
                "chunk_count": 1,
                "metadata": {},
            }
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.get_page_by_id("page-123")

        assert result is not None
        assert result.id == "page-123"

    @pytest.mark.asyncio
    async def test_list_pages_by_source(self):
        """Test list_pages_by_source returns list of pages."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"id": "page-1", "source_id": "src-1", "url": "https://example.com/1", "full_content": "Content 1", "section_title": None, "section_order": 0, "word_count": 2, "char_count": 9, "chunk_count": 1, "metadata": {}},
                {"id": "page-2", "source_id": "src-1", "url": "https://example.com/2", "full_content": "Content 2", "section_title": None, "section_order": 1, "word_count": 2, "char_count": 9, "chunk_count": 1, "metadata": {}},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        results = await repository.list_pages_by_source("src-1")

        assert len(results) == 2
        assert all(isinstance(p, PageMetadata) for p in results)

    @pytest.mark.asyncio
    async def test_delete_pages_by_source(self):
        """Test delete_pages_by_source returns deleted count."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[{"id": "page-1"}, {"id": "page-2"}])

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        count = await repository.delete_pages_by_source("src-123")

        assert count == 2

    @pytest.mark.asyncio
    async def test_update_chunk_count(self):
        """Test update_chunk_count executes update."""
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        await repository.update_chunk_count("page-123", 5)

        mock_conn.execute.assert_called_once()


class TestUtilityOperations:
    """Tests for utility operations."""

    @pytest.mark.asyncio
    async def test_list_unique_urls(self):
        """Test list_unique_urls returns distinct URLs."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"url": "https://example.com/1"},
                {"url": "https://example.com/2"},
                {"url": "https://example.com/3"},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        urls = await repository.list_unique_urls()

        assert len(urls) == 3
        assert "https://example.com/1" in urls

    @pytest.mark.asyncio
    async def test_list_unique_urls_by_source(self):
        """Test list_unique_urls with source filter."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"url": "https://example.com/1"},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        urls = await repository.list_unique_urls(source_id="src-123")

        assert len(urls) == 1

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health_check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repository = PostgresPageRepository(pool=mock_pool)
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

        repository = PostgresPageRepository(pool=mock_pool)
        repository._initialized = True

        result = await repository.health_check()

        assert result is False
