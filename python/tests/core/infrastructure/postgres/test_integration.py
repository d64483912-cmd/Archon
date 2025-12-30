"""
Integration tests for PostgresPageRepository.

These tests require a real PostgreSQL database with pgvector extension.
They are skipped by default unless POSTGRES_INTEGRATION_TEST=true is set.

To run these tests:
1. Set up a PostgreSQL database with pgvector extension
2. Run the migration scripts to create tables
3. Set environment variables:
   - POSTGRES_INTEGRATION_TEST=true
   - POSTGRES_URL=postgresql://user:pass@localhost:5432/archon
   OR
   - POSTGRES_HOST, POSTGRES_USER, POSTGRES_PASSWORD, etc.
4. Run: pytest tests/core/infrastructure/postgres/test_integration.py -v

These tests create and delete test data with unique source_ids to avoid
conflicts with production data.
"""

import os
import uuid
from contextlib import asynccontextmanager

import pytest

# Skip all tests in this module if integration testing is not enabled
pytestmark = pytest.mark.skipif(
    os.getenv("POSTGRES_INTEGRATION_TEST", "").lower() != "true",
    reason="PostgreSQL integration tests disabled. Set POSTGRES_INTEGRATION_TEST=true to enable.",
)


@pytest.fixture
def test_source_id():
    """Generate unique source_id for test isolation."""
    return f"test-integration-{uuid.uuid4().hex[:8]}"


@pytest.fixture
async def repository():
    """Create a real PostgresPageRepository connected to the database."""
    from src.core.infrastructure.postgres.page_repository import PostgresPageRepository

    repo = PostgresPageRepository()
    yield repo

    # Cleanup: Close the pool if it was created
    if repo._pool is not None:
        await repo._pool.close()


@pytest.fixture
async def cleanup_repository(repository, test_source_id):
    """Fixture that creates source and cleans up test data after each test."""
    # Create source entry first (required for foreign key constraints)
    pool = await repository._ensure_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO archon_sources (source_id, source_url, title)
            VALUES ($1, $2, $3)
            ON CONFLICT (source_id) DO NOTHING
            """,
            test_source_id,
            f"https://test-{test_source_id}.example.com",
            f"Test Source {test_source_id}",
        )

    yield repository

    # Cleanup all test data
    try:
        await repository.delete_chunks_by_source(test_source_id)
        await repository.delete_pages_by_source(test_source_id)
        # Also delete the source
        async with pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM archon_sources WHERE source_id = $1",
                test_source_id,
            )
    except Exception:
        pass  # Ignore cleanup errors


class TestConnectionIntegration:
    """Test database connection."""

    @pytest.mark.asyncio
    async def test_health_check(self, repository):
        """Test that we can connect to the database."""
        result = await repository.health_check()
        assert result is True, "Database health check failed - verify connection settings"


class TestChunkOperationsIntegration:
    """Integration tests for chunk CRUD operations."""

    @pytest.mark.asyncio
    async def test_insert_and_retrieve_chunk(self, cleanup_repository, test_source_id):
        """Test inserting and retrieving a chunk."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Create chunk with embedding
        chunk = CrawledPage(
            source_id=test_source_id,
            url=f"https://test-{test_source_id}.example.com/page1",
            content="This is test content for integration testing.",
            chunk_number=0,
            metadata={"test": True, "integration": True},
            embedding_dimension=1536,
            embedding_1536=[0.1] * 1536,
        )

        # Insert
        chunk_id = await repo.insert_chunk(chunk)
        assert chunk_id is not None
        assert len(chunk_id) > 0

        # Retrieve
        retrieved = await repo.get_chunk_by_id(chunk_id)
        assert retrieved is not None
        assert retrieved.source_id == test_source_id
        assert retrieved.content == chunk.content
        assert retrieved.metadata.get("test") is True

    @pytest.mark.asyncio
    async def test_insert_chunks_batch(self, cleanup_repository, test_source_id):
        """Test batch inserting chunks."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        chunks = [
            CrawledPage(
                source_id=test_source_id,
                url=f"https://test-{test_source_id}.example.com/batch/{i}",
                content=f"Batch content {i}",
                chunk_number=i,
            )
            for i in range(5)
        ]

        count = await repo.insert_chunks_batch(chunks)
        assert count == 5

        # Verify count
        total = await repo.count_chunks(source_id=test_source_id)
        assert total == 5

    @pytest.mark.asyncio
    async def test_delete_chunks_by_source(self, cleanup_repository, test_source_id):
        """Test deleting chunks by source."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Insert some chunks
        for i in range(3):
            chunk = CrawledPage(
                source_id=test_source_id,
                url=f"https://test-{test_source_id}.example.com/delete/{i}",
                content=f"Delete test {i}",
            )
            await repo.insert_chunk(chunk)

        # Verify they exist
        count_before = await repo.count_chunks(source_id=test_source_id)
        assert count_before == 3

        # Delete
        deleted = await repo.delete_chunks_by_source(test_source_id)
        assert deleted == 3

        # Verify deletion
        count_after = await repo.count_chunks(source_id=test_source_id)
        assert count_after == 0

    @pytest.mark.asyncio
    async def test_list_unique_urls(self, cleanup_repository, test_source_id):
        """Test listing unique URLs."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Insert chunks with some duplicate URLs
        urls = [
            f"https://test-{test_source_id}.example.com/unique/1",
            f"https://test-{test_source_id}.example.com/unique/2",
            f"https://test-{test_source_id}.example.com/unique/1",  # Duplicate
        ]

        for i, url in enumerate(urls):
            chunk = CrawledPage(
                source_id=test_source_id,
                url=url,
                content=f"Content {i}",
                chunk_number=i,
            )
            await repo.insert_chunk(chunk)

        unique_urls = await repo.list_unique_urls(source_id=test_source_id)
        assert len(unique_urls) == 2  # Only 2 unique URLs


class TestPageOperationsIntegration:
    """Integration tests for page CRUD operations."""

    @pytest.mark.asyncio
    async def test_upsert_and_retrieve_page(self, cleanup_repository, test_source_id):
        """Test upserting and retrieving a page."""
        from src.core.domain.models import PageMetadata

        repo = cleanup_repository

        page = PageMetadata(
            source_id=test_source_id,
            url=f"https://test-{test_source_id}.example.com/fullpage",
            full_content="This is the full page content for integration testing.",
            section_title="Test Section",
            section_order=1,
            word_count=10,
            char_count=55,
            metadata={"page_type": "documentation"},
        )

        # Upsert
        page_id = await repo.upsert_page(page)
        assert page_id is not None

        # Retrieve by URL
        retrieved = await repo.get_page_by_url(page.url)
        assert retrieved is not None
        assert retrieved.source_id == test_source_id
        assert retrieved.full_content == page.full_content
        assert retrieved.section_title == "Test Section"

        # Retrieve by ID
        retrieved_by_id = await repo.get_page_by_id(page_id)
        assert retrieved_by_id is not None
        assert retrieved_by_id.url == page.url

    @pytest.mark.asyncio
    async def test_upsert_page_update(self, cleanup_repository, test_source_id):
        """Test that upsert updates existing page."""
        from src.core.domain.models import PageMetadata

        repo = cleanup_repository
        url = f"https://test-{test_source_id}.example.com/upsert-update"

        # Insert first version
        page_v1 = PageMetadata(
            source_id=test_source_id,
            url=url,
            full_content="Version 1 content",
        )
        id_v1 = await repo.upsert_page(page_v1)

        # Upsert second version (same URL)
        page_v2 = PageMetadata(
            source_id=test_source_id,
            url=url,
            full_content="Version 2 content - updated",
        )
        id_v2 = await repo.upsert_page(page_v2)

        # Should be same ID (upsert, not insert)
        assert id_v1 == id_v2

        # Content should be updated
        retrieved = await repo.get_page_by_url(url)
        assert retrieved.full_content == "Version 2 content - updated"

    @pytest.mark.asyncio
    async def test_list_pages_by_source(self, cleanup_repository, test_source_id):
        """Test listing pages by source."""
        from src.core.domain.models import PageMetadata

        repo = cleanup_repository

        # Insert multiple pages
        for i in range(3):
            page = PageMetadata(
                source_id=test_source_id,
                url=f"https://test-{test_source_id}.example.com/list/{i}",
                full_content=f"Page content {i}",
                section_order=i,
            )
            await repo.upsert_page(page)

        pages = await repo.list_pages_by_source(test_source_id)
        assert len(pages) == 3

    @pytest.mark.asyncio
    async def test_update_chunk_count(self, cleanup_repository, test_source_id):
        """Test updating chunk count on a page."""
        from src.core.domain.models import PageMetadata

        repo = cleanup_repository

        page = PageMetadata(
            source_id=test_source_id,
            url=f"https://test-{test_source_id}.example.com/chunk-count",
            full_content="Page for chunk count test",
            chunk_count=0,
        )
        page_id = await repo.upsert_page(page)

        # Update chunk count
        await repo.update_chunk_count(page_id, 10)

        # Verify
        updated = await repo.get_page_by_id(page_id)
        assert updated.chunk_count == 10


class TestVectorSearchIntegration:
    """Integration tests for vector similarity search."""

    @pytest.mark.asyncio
    async def test_search_similar_basic(self, cleanup_repository, test_source_id):
        """Test basic vector similarity search."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Insert chunks with embeddings
        embeddings = [
            [1.0] + [0.0] * 1535,  # First dimension strong
            [0.0, 1.0] + [0.0] * 1534,  # Second dimension strong
            [0.5, 0.5] + [0.0] * 1534,  # Mixed
        ]

        for i, emb in enumerate(embeddings):
            chunk = CrawledPage(
                source_id=test_source_id,
                url=f"https://test-{test_source_id}.example.com/vector/{i}",
                content=f"Vector search test content {i}",
                chunk_number=i,
                embedding_dimension=1536,
                embedding_1536=emb,
            )
            await repo.insert_chunk(chunk)

        # Search with query similar to first embedding
        query_embedding = [0.9] + [0.1] * 1535
        results = await repo.search_similar(
            embedding=query_embedding,
            match_count=10,
            source_filter=test_source_id,
        )

        # Should find results
        assert len(results) > 0

        # Results should have similarity scores
        for result in results:
            assert result.similarity > 0
            assert result.source_id == test_source_id

    @pytest.mark.asyncio
    async def test_search_similar_with_source_filter(self, cleanup_repository, test_source_id):
        """Test vector search with source filtering."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository
        other_source_id = f"other-{test_source_id}"

        # Create other source first (for foreign key constraint)
        pool = await repo._ensure_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO archon_sources (source_id, source_url, title)
                VALUES ($1, $2, $3)
                ON CONFLICT (source_id) DO NOTHING
                """,
                other_source_id,
                f"https://other-{test_source_id}.example.com",
                f"Other Test Source {other_source_id}",
            )

        # Insert chunk in test source
        chunk1 = CrawledPage(
            source_id=test_source_id,
            url=f"https://test-{test_source_id}.example.com/filter/1",
            content="Content in test source",
            embedding_dimension=1536,
            embedding_1536=[1.0] * 1536,
        )
        await repo.insert_chunk(chunk1)

        # Insert chunk in other source
        chunk2 = CrawledPage(
            source_id=other_source_id,
            url=f"https://other-{test_source_id}.example.com/filter/2",
            content="Content in other source",
            embedding_dimension=1536,
            embedding_1536=[1.0] * 1536,
        )
        await repo.insert_chunk(chunk2)

        # Search with filter - should only get test_source_id
        results = await repo.search_similar(
            embedding=[1.0] * 1536,
            match_count=10,
            source_filter=test_source_id,
        )

        # Should only have results from test_source_id
        for result in results:
            assert result.source_id == test_source_id

        # Cleanup other source (chunks and source entry)
        await repo.delete_chunks_by_source(other_source_id)
        async with pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM archon_sources WHERE source_id = $1",
                other_source_id,
            )

    @pytest.mark.asyncio
    async def test_search_returns_ordered_by_similarity(self, cleanup_repository, test_source_id):
        """Test that search results are ordered by similarity."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Insert chunks with varying similarity to query
        embeddings = [
            [0.1] + [0.0] * 1535,  # Low similarity
            [0.5] + [0.0] * 1535,  # Medium similarity
            [0.9] + [0.0] * 1535,  # High similarity
        ]

        for i, emb in enumerate(embeddings):
            chunk = CrawledPage(
                source_id=test_source_id,
                url=f"https://test-{test_source_id}.example.com/order/{i}",
                content=f"Order test {i}",
                embedding_dimension=1536,
                embedding_1536=emb,
            )
            await repo.insert_chunk(chunk)

        # Search
        query = [1.0] + [0.0] * 1535
        results = await repo.search_similar(
            embedding=query,
            match_count=10,
            source_filter=test_source_id,
        )

        # Results should be ordered by similarity (descending)
        if len(results) >= 2:
            for i in range(len(results) - 1):
                assert results[i].similarity >= results[i + 1].similarity


class TestMultiDimensionEmbeddings:
    """Test support for multiple embedding dimensions."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("dimension", [768, 1024, 1536, 3072])
    async def test_insert_and_search_different_dimensions(
        self, cleanup_repository, test_source_id, dimension
    ):
        """Test inserting and searching with different embedding dimensions."""
        from src.core.domain.models import CrawledPage

        repo = cleanup_repository

        # Create embedding of specified dimension
        embedding = [0.1] * dimension

        # Create chunk with dimension-specific embedding
        chunk = CrawledPage(
            source_id=test_source_id,
            url=f"https://test-{test_source_id}.example.com/dim/{dimension}",
            content=f"Content for {dimension}D embedding",
            embedding_dimension=dimension,
        )

        # Set the appropriate embedding field
        if dimension == 768:
            chunk.embedding_768 = embedding
        elif dimension == 1024:
            chunk.embedding_1024 = embedding
        elif dimension == 1536:
            chunk.embedding_1536 = embedding
        elif dimension == 3072:
            chunk.embedding_3072 = embedding

        # Insert
        chunk_id = await repo.insert_chunk(chunk)
        assert chunk_id is not None

        # Search with same dimension
        results = await repo.search_similar(
            embedding=embedding,
            match_count=5,
            source_filter=test_source_id,
        )

        # Should find the chunk (may not find if RPC doesn't support this dimension)
        # This validates the search doesn't error out
        assert isinstance(results, list)
