"""
Unit tests for core domain models.

Tests CrawledPage, PageMetadata, and SearchResult models
to ensure proper serialization and conversion.
"""

import pytest

from src.core.domain.models import CrawledPage, PageMetadata, SearchResult


class TestCrawledPage:
    """Tests for CrawledPage model."""

    def test_create_basic_chunk(self):
        """Test creating a basic chunk without embeddings."""
        chunk = CrawledPage(
            source_id="src-123",
            url="https://example.com/page",
            chunk_number=0,
            content="This is test content",
            metadata={"title": "Test Page"},
        )

        assert chunk.source_id == "src-123"
        assert chunk.url == "https://example.com/page"
        assert chunk.chunk_number == 0
        assert chunk.content == "This is test content"
        assert chunk.metadata == {"title": "Test Page"}
        assert chunk.id is None
        assert chunk.embedding is None

    def test_create_chunk_with_embedding(self):
        """Test creating a chunk with embedding."""
        embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
        chunk = CrawledPage(
            source_id="src-123",
            url="https://example.com/page",
            chunk_number=0,
            content="Content with embedding",
            metadata={},
            embedding=embedding,
            embedding_model="text-embedding-3-small",
            embedding_dimension=5,
        )

        assert chunk.embedding == embedding
        assert chunk.embedding_model == "text-embedding-3-small"
        assert chunk.embedding_dimension == 5

    def test_create_chunk_with_multi_dimensional_embeddings(self):
        """Test creating chunk with multiple embedding dimensions."""
        chunk = CrawledPage(
            source_id="src-123",
            url="https://example.com/page",
            chunk_number=0,
            content="Multi-dimensional content",
            metadata={},
            embedding_768=[0.1] * 768,
            embedding_1024=[0.2] * 1024,
            embedding_1536=[0.3] * 1536,
            embedding_3072=[0.4] * 3072,
        )

        assert len(chunk.embedding_768) == 768
        assert len(chunk.embedding_1024) == 1024
        assert len(chunk.embedding_1536) == 1536
        assert len(chunk.embedding_3072) == 3072

    def test_to_insert_dict_basic(self):
        """Test conversion to insert dictionary."""
        chunk = CrawledPage(
            source_id="src-123",
            page_id="page-456",
            url="https://example.com/page",
            chunk_number=1,
            content="Insert test content",
            metadata={"key": "value"},
        )

        insert_dict = chunk.to_insert_dict()

        assert insert_dict["source_id"] == "src-123"
        assert insert_dict["page_id"] == "page-456"
        assert insert_dict["url"] == "https://example.com/page"
        assert insert_dict["chunk_number"] == 1
        assert insert_dict["content"] == "Insert test content"
        assert insert_dict["metadata"] == {"key": "value"}
        # Should not include None values
        assert "id" not in insert_dict
        assert "embedding" not in insert_dict

    def test_to_insert_dict_with_embedding_column(self):
        """Test conversion with specific embedding column."""
        embedding = [0.5] * 1536
        chunk = CrawledPage(
            source_id="src-123",
            url="https://example.com/page",
            chunk_number=0,
            content="Content",
            metadata={},
            embedding_1536=embedding,
            embedding_dimension=1536,  # Required for get_active_embedding()
        )

        insert_dict = chunk.to_insert_dict(embedding_column="embedding_1536")

        assert insert_dict["embedding_1536"] == embedding
        assert "embedding_768" not in insert_dict


class TestPageMetadata:
    """Tests for PageMetadata model."""

    def test_create_basic_page(self):
        """Test creating basic page metadata."""
        page = PageMetadata(
            source_id="src-123",
            url="https://example.com/full-page",
            full_content="Full page content here",
        )

        assert page.source_id == "src-123"
        assert page.url == "https://example.com/full-page"
        assert page.full_content == "Full page content here"
        assert page.id is None
        assert page.word_count == 0
        assert page.chunk_count == 0

    def test_create_page_with_all_fields(self):
        """Test creating page with all optional fields."""
        page = PageMetadata(
            id="page-uuid-123",
            source_id="src-123",
            url="https://example.com/full-page",
            full_content="Full page content",
            section_title="Getting Started",
            section_order=1,
            word_count=100,
            char_count=500,
            chunk_count=3,
            metadata={"author": "Test Author"},
        )

        assert page.id == "page-uuid-123"
        assert page.section_title == "Getting Started"
        assert page.section_order == 1
        assert page.word_count == 100
        assert page.char_count == 500
        assert page.chunk_count == 3
        assert page.metadata == {"author": "Test Author"}

    def test_to_insert_dict(self):
        """Test conversion to insert dictionary."""
        page = PageMetadata(
            source_id="src-123",
            url="https://example.com/page",
            full_content="Content",
            word_count=10,
        )

        insert_dict = page.to_insert_dict()

        assert insert_dict["source_id"] == "src-123"
        assert insert_dict["url"] == "https://example.com/page"
        assert insert_dict["full_content"] == "Content"
        assert insert_dict["word_count"] == 10
        # Should not include None id
        assert "id" not in insert_dict


class TestSearchResult:
    """Tests for SearchResult model."""

    def test_create_search_result(self):
        """Test creating a search result."""
        result = SearchResult(
            id="result-123",
            content="Matching content",
            url="https://example.com/match",
            similarity=0.95,
            metadata={"section": "Introduction"},
        )

        assert result.id == "result-123"
        assert result.content == "Matching content"
        assert result.url == "https://example.com/match"
        assert result.similarity == 0.95
        assert result.metadata == {"section": "Introduction"}

    def test_from_rpc_result(self):
        """Test creating SearchResult from RPC response."""
        rpc_row = {
            "id": "rpc-result-456",
            "content": "RPC matched content",
            "url": "https://example.com/rpc-match",
            "similarity": 0.87,
            "metadata": {"source": "docs"},
            "chunk_number": 2,
            "source_id": "src-789",
        }

        result = SearchResult.from_rpc_result(rpc_row)

        assert result.id == "rpc-result-456"
        assert result.content == "RPC matched content"
        assert result.url == "https://example.com/rpc-match"
        assert result.similarity == 0.87
        assert result.metadata["source"] == "docs"
        assert result.chunk_number == 2
        assert result.source_id == "src-789"

    def test_from_rpc_result_with_defaults(self):
        """Test from_rpc_result with missing optional fields."""
        rpc_row = {
            "content": "Minimal content",
            "similarity": 0.5,
        }

        result = SearchResult.from_rpc_result(rpc_row)

        assert result.content == "Minimal content"
        assert result.similarity == 0.5
        assert result.id is None
        assert result.url == ""  # Default empty string from from_rpc_result
        assert result.metadata == {}

    def test_from_rpc_result_with_integer_id(self):
        """Test that integer ID from database is converted to string."""
        # Supabase returns integer IDs, but model expects string
        rpc_row = {
            "id": 42,  # Integer, not string
            "content": "Content with int ID",
            "url": "https://example.com/int-id",
            "similarity": 0.85,
        }

        result = SearchResult.from_rpc_result(rpc_row)

        # ID should be converted to string
        assert result.id == "42"
        assert isinstance(result.id, str)

    def test_from_postgres_row_with_none_id(self):
        """Test that None ID is preserved in from_postgres_row (consistent with from_rpc_result)."""
        row = {
            "content": "Content without ID",
            "url": "https://example.com/no-id",
        }

        result = SearchResult.from_postgres_row(row, similarity=0.75)

        # ID should be None, not empty string
        assert result.id is None
        assert result.similarity == 0.75

    def test_from_postgres_row_with_integer_id(self):
        """Test that integer ID from PostgreSQL is converted to string."""
        row = {
            "id": 123,
            "content": "Content with int ID",
            "url": "https://example.com/pg-int-id",
        }

        result = SearchResult.from_postgres_row(row, similarity=0.80)

        assert result.id == "123"
        assert isinstance(result.id, str)

    def test_model_dump(self):
        """Test conversion to dictionary using Pydantic model_dump."""
        result = SearchResult(
            id="dict-test",
            content="Dict content",
            url="https://example.com",
            similarity=0.9,
            metadata={"key": "value"},
            chunk_number=5,
            source_id="src-123",
            page_id="page-456",
        )

        result_dict = result.model_dump()

        assert result_dict["id"] == "dict-test"
        assert result_dict["content"] == "Dict content"
        assert result_dict["url"] == "https://example.com"
        assert result_dict["similarity"] == 0.9
        assert result_dict["metadata"] == {"key": "value"}
        assert result_dict["chunk_number"] == 5
        assert result_dict["source_id"] == "src-123"
        assert result_dict["page_id"] == "page-456"


class TestModelEdgeCases:
    """Edge case tests for domain models."""

    def test_crawled_page_empty_content(self):
        """Test CrawledPage with empty content."""
        chunk = CrawledPage(
            source_id="src",
            url="https://example.com",
            chunk_number=0,
            content="",
            metadata={},
        )
        assert chunk.content == ""

    def test_page_metadata_empty_content(self):
        """Test PageMetadata with empty content."""
        page = PageMetadata(
            source_id="src",
            url="https://example.com",
            full_content="",
        )
        assert page.full_content == ""

    def test_search_result_zero_similarity(self):
        """Test SearchResult with zero similarity."""
        result = SearchResult(
            url="https://example.com",
            content="Zero similarity content",
            similarity=0.0,
        )
        assert result.similarity == 0.0

    def test_search_result_perfect_similarity(self):
        """Test SearchResult with perfect similarity."""
        result = SearchResult(
            url="https://example.com",
            content="Perfect match",
            similarity=1.0,
        )
        assert result.similarity == 1.0
