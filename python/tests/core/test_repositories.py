"""
Unit tests for repository implementations.

Uses InMemoryPageRepository for testing without database dependencies.
"""

import pytest

from src.core.domain.models import CrawledPage, PageMetadata, SearchResult
from src.core.infrastructure.memory.page_repository import InMemoryPageRepository


@pytest.fixture
def repository():
    """Create a fresh InMemoryPageRepository for each test."""
    return InMemoryPageRepository()


@pytest.fixture
def sample_chunk():
    """Create a sample chunk with embedding."""
    return CrawledPage(
        source_id="src-test",
        page_id="page-1",
        url="https://example.com/test",
        chunk_number=0,
        content="This is test content for vector search",
        metadata={"title": "Test Document"},
        embedding=[0.1, 0.2, 0.3, 0.4, 0.5],
        embedding_model="test-model",
        embedding_dimension=5,
    )


@pytest.fixture
def sample_page():
    """Create a sample page metadata."""
    return PageMetadata(
        source_id="src-test",
        url="https://example.com/test",
        full_content="Full content of the test page",
        section_title="Test Section",
        section_order=1,
        word_count=6,
        char_count=30,
    )


class TestInMemoryChunkOperations:
    """Tests for chunk CRUD operations."""

    @pytest.mark.asyncio
    async def test_insert_chunk(self, repository, sample_chunk):
        """Test inserting a single chunk."""
        chunk_id = await repository.insert_chunk(sample_chunk)

        assert chunk_id is not None
        assert len(chunk_id) > 0

    @pytest.mark.asyncio
    async def test_insert_and_retrieve_chunk(self, repository, sample_chunk):
        """Test inserting and then retrieving a chunk."""
        chunk_id = await repository.insert_chunk(sample_chunk)

        retrieved = await repository.get_chunk_by_id(chunk_id)

        assert retrieved is not None
        assert retrieved.content == sample_chunk.content
        assert retrieved.url == sample_chunk.url
        assert retrieved.source_id == sample_chunk.source_id

    @pytest.mark.asyncio
    async def test_insert_chunks_batch(self, repository):
        """Test batch insertion of chunks."""
        chunks = [
            CrawledPage(
                source_id="src-batch",
                url=f"https://example.com/page{i}",
                chunk_number=i,
                content=f"Content chunk {i}",
                metadata={},
                embedding=[0.1 * i, 0.2 * i, 0.3 * i],
            )
            for i in range(5)
        ]

        count = await repository.insert_chunks_batch(chunks)

        assert count == 5

    @pytest.mark.asyncio
    async def test_delete_chunks_by_url(self, repository):
        """Test deleting chunks by URL."""
        # Insert chunks
        for i in range(3):
            await repository.insert_chunk(
                CrawledPage(
                    source_id="src-del",
                    url="https://example.com/to-delete",
                    chunk_number=i,
                    content=f"Delete me {i}",
                    metadata={},
                )
            )

        # Delete
        deleted = await repository.delete_chunks_by_url(
            ["https://example.com/to-delete"]
        )

        assert deleted == 3

    @pytest.mark.asyncio
    async def test_delete_chunks_by_source(self, repository):
        """Test deleting all chunks for a source."""
        source_id = "src-to-delete"

        # Insert chunks for this source
        for i in range(4):
            await repository.insert_chunk(
                CrawledPage(
                    source_id=source_id,
                    url=f"https://example.com/page{i}",
                    chunk_number=0,
                    content=f"Content {i}",
                    metadata={},
                )
            )

        # Insert chunk for different source
        await repository.insert_chunk(
            CrawledPage(
                source_id="other-source",
                url="https://example.com/other",
                chunk_number=0,
                content="Keep this",
                metadata={},
            )
        )

        # Delete source chunks
        deleted = await repository.delete_chunks_by_source(source_id)

        assert deleted == 4

        # Verify other source chunk still exists
        count = await repository.count_chunks("other-source")
        assert count == 1

    @pytest.mark.asyncio
    async def test_count_chunks(self, repository):
        """Test counting chunks."""
        source_id = "src-count"

        # Initially empty
        count = await repository.count_chunks(source_id)
        assert count == 0

        # Add chunks
        for i in range(3):
            await repository.insert_chunk(
                CrawledPage(
                    source_id=source_id,
                    url=f"https://example.com/count{i}",
                    chunk_number=0,
                    content=f"Count content {i}",
                    metadata={},
                )
            )

        count = await repository.count_chunks(source_id)
        assert count == 3

    @pytest.mark.asyncio
    async def test_count_chunks_all(self, repository):
        """Test counting all chunks without source filter."""
        for i in range(5):
            await repository.insert_chunk(
                CrawledPage(
                    source_id=f"src-{i % 2}",
                    url=f"https://example.com/all{i}",
                    chunk_number=0,
                    content=f"All content {i}",
                    metadata={},
                )
            )

        total = await repository.count_chunks()
        assert total == 5


class TestInMemoryPageOperations:
    """Tests for page CRUD operations."""

    @pytest.mark.asyncio
    async def test_upsert_page(self, repository, sample_page):
        """Test upserting a page."""
        page_id = await repository.upsert_page(sample_page)

        assert page_id is not None
        assert len(page_id) > 0

    @pytest.mark.asyncio
    async def test_upsert_page_update(self, repository):
        """Test that upsert updates existing page."""
        url = "https://example.com/upsert-test"

        # First insert
        page1 = PageMetadata(
            source_id="src-1",
            url=url,
            full_content="Original content",
        )
        id1 = await repository.upsert_page(page1)

        # Second upsert with same URL
        page2 = PageMetadata(
            source_id="src-1",
            url=url,
            full_content="Updated content",
        )
        id2 = await repository.upsert_page(page2)

        # Should be same ID (updated)
        assert id1 == id2

        # Content should be updated
        retrieved = await repository.get_page_by_url(url)
        assert retrieved.full_content == "Updated content"

    @pytest.mark.asyncio
    async def test_upsert_pages_batch(self, repository):
        """Test batch page upsert."""
        pages = [
            PageMetadata(
                source_id="src-batch",
                url=f"https://example.com/batch-page{i}",
                full_content=f"Batch content {i}",
            )
            for i in range(3)
        ]

        url_to_id = await repository.upsert_pages_batch(pages)

        assert len(url_to_id) == 3
        for page in pages:
            assert page.url in url_to_id

    @pytest.mark.asyncio
    async def test_get_page_by_url(self, repository, sample_page):
        """Test retrieving page by URL."""
        await repository.upsert_page(sample_page)

        retrieved = await repository.get_page_by_url(sample_page.url)

        assert retrieved is not None
        assert retrieved.full_content == sample_page.full_content

    @pytest.mark.asyncio
    async def test_get_page_by_id(self, repository, sample_page):
        """Test retrieving page by ID."""
        page_id = await repository.upsert_page(sample_page)

        retrieved = await repository.get_page_by_id(page_id)

        assert retrieved is not None
        assert retrieved.url == sample_page.url

    @pytest.mark.asyncio
    async def test_get_nonexistent_page(self, repository):
        """Test retrieving non-existent page returns None."""
        result = await repository.get_page_by_url("https://nonexistent.com")
        assert result is None

        result = await repository.get_page_by_id("nonexistent-id")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_pages_by_source(self, repository):
        """Test listing pages by source."""
        source_id = "src-list"

        for i in range(4):
            await repository.upsert_page(
                PageMetadata(
                    source_id=source_id,
                    url=f"https://example.com/list{i}",
                    full_content=f"List content {i}",
                    section_title="Section A" if i < 2 else "Section B",
                )
            )

        pages = await repository.list_pages_by_source(source_id)
        assert len(pages) == 4

    @pytest.mark.asyncio
    async def test_list_pages_by_source_with_section_filter(self, repository):
        """Test listing pages filtered by section."""
        source_id = "src-section"

        await repository.upsert_page(
            PageMetadata(
                source_id=source_id,
                url="https://example.com/section-a",
                full_content="Section A content",
                section_title="Section A",
            )
        )
        await repository.upsert_page(
            PageMetadata(
                source_id=source_id,
                url="https://example.com/section-b",
                full_content="Section B content",
                section_title="Section B",
            )
        )

        pages = await repository.list_pages_by_source(
            source_id, section_filter="Section A"
        )

        assert len(pages) == 1
        assert pages[0].section_title == "Section A"

    @pytest.mark.asyncio
    async def test_delete_pages_by_source(self, repository):
        """Test deleting pages by source."""
        source_id = "src-del-pages"

        for i in range(3):
            await repository.upsert_page(
                PageMetadata(
                    source_id=source_id,
                    url=f"https://example.com/del-page{i}",
                    full_content=f"Delete content {i}",
                )
            )

        deleted = await repository.delete_pages_by_source(source_id)

        assert deleted == 3

        pages = await repository.list_pages_by_source(source_id)
        assert len(pages) == 0

    @pytest.mark.asyncio
    async def test_update_chunk_count(self, repository, sample_page):
        """Test updating chunk count for a page."""
        page_id = await repository.upsert_page(sample_page)

        await repository.update_chunk_count(page_id, 5)

        retrieved = await repository.get_page_by_id(page_id)
        assert retrieved.chunk_count == 5


class TestInMemoryVectorSearch:
    """Tests for vector similarity search."""

    @pytest.mark.asyncio
    async def test_search_similar_exact_match(self, repository):
        """Test search with exact embedding match."""
        embedding = [0.1, 0.2, 0.3, 0.4, 0.5]

        await repository.insert_chunk(
            CrawledPage(
                source_id="src-search",
                url="https://example.com/exact",
                chunk_number=0,
                content="Exact match content",
                metadata={},
                embedding=embedding,
            )
        )

        results = await repository.search_similar(embedding, match_count=10)

        assert len(results) == 1
        assert results[0].similarity == pytest.approx(1.0, abs=0.001)
        assert results[0].content == "Exact match content"

    @pytest.mark.asyncio
    async def test_search_similar_ranked_results(self, repository):
        """Test that results are ranked by similarity."""
        query = [1.0, 0.0, 0.0, 0.0, 0.0]

        # Insert chunks with different similarity to query
        await repository.insert_chunk(
            CrawledPage(
                source_id="src",
                url="https://example.com/high",
                chunk_number=0,
                content="High similarity",
                metadata={},
                embedding=[0.9, 0.1, 0.0, 0.0, 0.0],  # High similarity
            )
        )
        await repository.insert_chunk(
            CrawledPage(
                source_id="src",
                url="https://example.com/low",
                chunk_number=0,
                content="Low similarity",
                metadata={},
                embedding=[0.1, 0.9, 0.0, 0.0, 0.0],  # Lower similarity
            )
        )

        results = await repository.search_similar(query, match_count=10)

        assert len(results) == 2
        assert results[0].content == "High similarity"
        assert results[1].content == "Low similarity"
        assert results[0].similarity > results[1].similarity

    @pytest.mark.asyncio
    async def test_search_similar_with_source_filter(self, repository):
        """Test search filtered by source."""
        embedding = [0.5, 0.5, 0.0, 0.0, 0.0]

        await repository.insert_chunk(
            CrawledPage(
                source_id="src-a",
                url="https://example.com/a",
                chunk_number=0,
                content="Source A content",
                metadata={},
                embedding=embedding,
            )
        )
        await repository.insert_chunk(
            CrawledPage(
                source_id="src-b",
                url="https://example.com/b",
                chunk_number=0,
                content="Source B content",
                metadata={},
                embedding=embedding,
            )
        )

        results = await repository.search_similar(
            embedding, match_count=10, source_filter="src-a"
        )

        assert len(results) == 1
        assert "Source A" in results[0].content

    @pytest.mark.asyncio
    async def test_search_similar_match_count_limit(self, repository):
        """Test that match_count limits results."""
        embedding = [0.5, 0.5, 0.0, 0.0, 0.0]

        for i in range(10):
            await repository.insert_chunk(
                CrawledPage(
                    source_id="src",
                    url=f"https://example.com/page{i}",
                    chunk_number=0,
                    content=f"Content {i}",
                    metadata={},
                    embedding=embedding,
                )
            )

        results = await repository.search_similar(embedding, match_count=3)

        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_search_similar_no_embeddings(self, repository):
        """Test search when no chunks have embeddings."""
        await repository.insert_chunk(
            CrawledPage(
                source_id="src",
                url="https://example.com/no-emb",
                chunk_number=0,
                content="No embedding",
                metadata={},
                # No embedding
            )
        )

        results = await repository.search_similar(
            [0.1, 0.2, 0.3], match_count=10
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_similar_empty_repository(self, repository):
        """Test search on empty repository."""
        results = await repository.search_similar(
            [0.1, 0.2, 0.3], match_count=10
        )

        assert len(results) == 0


class TestInMemoryUtilityOperations:
    """Tests for utility operations."""

    @pytest.mark.asyncio
    async def test_list_unique_urls(self, repository):
        """Test listing unique URLs."""
        # Insert chunks with some duplicate URLs
        for i in range(3):
            for j in range(2):  # 2 chunks per URL
                await repository.insert_chunk(
                    CrawledPage(
                        source_id="src",
                        url=f"https://example.com/url{i}",
                        chunk_number=j,
                        content=f"Content {i}-{j}",
                        metadata={},
                    )
                )

        urls = await repository.list_unique_urls()

        assert len(urls) == 3

    @pytest.mark.asyncio
    async def test_list_unique_urls_with_source_filter(self, repository):
        """Test listing unique URLs filtered by source."""
        await repository.insert_chunk(
            CrawledPage(
                source_id="src-1",
                url="https://example.com/src1",
                chunk_number=0,
                content="Source 1",
                metadata={},
            )
        )
        await repository.insert_chunk(
            CrawledPage(
                source_id="src-2",
                url="https://example.com/src2",
                chunk_number=0,
                content="Source 2",
                metadata={},
            )
        )

        urls = await repository.list_unique_urls(source_id="src-1")

        assert len(urls) == 1
        assert "src1" in urls[0]

    @pytest.mark.asyncio
    async def test_health_check(self, repository):
        """Test health check returns True."""
        is_healthy = await repository.health_check()

        assert is_healthy is True

    @pytest.mark.asyncio
    async def test_clear(self, repository):
        """Test clearing all data."""
        # Add some data
        await repository.insert_chunk(
            CrawledPage(
                source_id="src",
                url="https://example.com",
                chunk_number=0,
                content="To be cleared",
                metadata={},
            )
        )
        await repository.upsert_page(
            PageMetadata(
                source_id="src",
                url="https://example.com",
                full_content="Page to clear",
            )
        )

        # Clear
        repository.clear()

        # Verify empty
        count = await repository.count_chunks()
        assert count == 0

        pages = await repository.list_pages_by_source("src")
        assert len(pages) == 0
