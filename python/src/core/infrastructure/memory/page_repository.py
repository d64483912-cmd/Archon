"""
InMemoryPageRepository - In-memory implementation for testing.

Provides a fast, isolated repository implementation that doesn't
require any external database. Uses numpy for vector similarity.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

import numpy as np

from ...domain.interfaces import IPageRepository
from ...domain.models import CrawledPage, PageMetadata, SearchResult


class InMemoryPageRepository(IPageRepository):
    """
    In-memory repository for unit testing.

    Stores all data in dictionaries. Vector similarity is computed
    using numpy cosine similarity.

    Usage:
        from src.core.infrastructure.memory import InMemoryPageRepository
        from src.core import override_repository, reset

        repo = InMemoryPageRepository()
        override_repository(repo)
        # ... run tests ...
        reset()
    """

    def __init__(self):
        """Initialize empty storage."""
        self._chunks: dict[str, dict[str, Any]] = {}  # id -> chunk data
        self._pages: dict[str, dict[str, Any]] = {}  # id -> page data
        self._url_to_page_id: dict[str, str] = {}  # url -> page_id

    def clear(self) -> None:
        """Clear all stored data. Useful for test cleanup."""
        self._chunks.clear()
        self._pages.clear()
        self._url_to_page_id.clear()

    # =========================================================================
    # Chunk Operations
    # =========================================================================

    async def search_similar(
        self,
        embedding: list[float],
        match_count: int = 10,
        source_filter: str | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """Perform vector similarity search using cosine similarity."""
        query_vec = np.array(embedding)
        query_norm = np.linalg.norm(query_vec)

        if query_norm == 0:
            return []

        results = []
        for chunk_id, chunk_data in self._chunks.items():
            # Apply source filter
            if source_filter and chunk_data.get("source_id") != source_filter:
                continue

            # Apply metadata filter
            if metadata_filter:
                chunk_meta = chunk_data.get("metadata", {})
                if not all(chunk_meta.get(k) == v for k, v in metadata_filter.items()):
                    continue

            # Get embedding
            chunk_embedding = chunk_data.get("embedding")
            if not chunk_embedding:
                continue

            # Compute cosine similarity
            chunk_vec = np.array(chunk_embedding)
            chunk_norm = np.linalg.norm(chunk_vec)

            if chunk_norm == 0:
                continue

            similarity = float(np.dot(query_vec, chunk_vec) / (query_norm * chunk_norm))

            # Clip to [0, 1] for consistency
            similarity = max(0.0, min(1.0, similarity))

            results.append(
                SearchResult(
                    id=chunk_id,
                    url=chunk_data.get("url", ""),
                    content=chunk_data.get("content", ""),
                    chunk_number=chunk_data.get("chunk_number", 0),
                    metadata=chunk_data.get("metadata", {}),
                    similarity=similarity,
                    page_id=chunk_data.get("page_id"),
                    source_id=chunk_data.get("source_id"),
                )
            )

        # Sort by similarity descending and limit
        results.sort(key=lambda r: r.similarity, reverse=True)
        return results[:match_count]

    async def insert_chunk(self, chunk: CrawledPage) -> str:
        """Insert a single chunk and return its ID."""
        chunk_id = chunk.id or str(uuid.uuid4())

        self._chunks[chunk_id] = {
            "id": chunk_id,
            "source_id": chunk.source_id,
            "page_id": chunk.page_id,
            "url": chunk.url,
            "chunk_number": chunk.chunk_number,
            "content": chunk.content,
            "metadata": chunk.metadata,
            "embedding": chunk.get_active_embedding(),
            "embedding_model": chunk.embedding_model,
            "embedding_dimension": chunk.embedding_dimension,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        return chunk_id

    async def insert_chunks_batch(
        self,
        chunks: list[CrawledPage],
        embedding_column: str | None = None,
    ) -> int:
        """Insert multiple chunks."""
        count = 0
        for chunk in chunks:
            await self.insert_chunk(chunk)
            count += 1
        return count

    async def delete_chunks_by_url(self, urls: list[str]) -> int:
        """Delete chunks by URL."""
        urls_set = set(urls)
        to_delete = [
            chunk_id
            for chunk_id, chunk_data in self._chunks.items()
            if chunk_data.get("url") in urls_set
        ]

        for chunk_id in to_delete:
            del self._chunks[chunk_id]

        return len(to_delete)

    async def delete_chunks_by_source(self, source_id: str) -> int:
        """Delete all chunks for a source."""
        to_delete = [
            chunk_id
            for chunk_id, chunk_data in self._chunks.items()
            if chunk_data.get("source_id") == source_id
        ]

        for chunk_id in to_delete:
            del self._chunks[chunk_id]

        return len(to_delete)

    async def get_chunk_by_id(self, chunk_id: str) -> CrawledPage | None:
        """Get a chunk by ID."""
        chunk_data = self._chunks.get(chunk_id)
        if not chunk_data:
            return None

        return CrawledPage(
            id=chunk_data["id"],
            source_id=chunk_data["source_id"],
            page_id=chunk_data.get("page_id"),
            url=chunk_data["url"],
            chunk_number=chunk_data.get("chunk_number", 0),
            content=chunk_data["content"],
            metadata=chunk_data.get("metadata", {}),
            embedding=chunk_data.get("embedding"),
            embedding_model=chunk_data.get("embedding_model"),
            embedding_dimension=chunk_data.get("embedding_dimension"),
        )

    async def count_chunks(self, source_id: str | None = None) -> int:
        """Count chunks, optionally filtered by source."""
        if source_id is None:
            return len(self._chunks)

        return sum(
            1
            for chunk_data in self._chunks.values()
            if chunk_data.get("source_id") == source_id
        )

    # =========================================================================
    # Page Operations
    # =========================================================================

    async def upsert_page(self, page: PageMetadata) -> str:
        """Insert or update a page."""
        # Check if page exists by URL
        existing_id = self._url_to_page_id.get(page.url)
        page_id = existing_id or page.id or str(uuid.uuid4())

        now = datetime.now(timezone.utc).isoformat()

        self._pages[page_id] = {
            "id": page_id,
            "source_id": page.source_id,
            "url": page.url,
            "full_content": page.full_content,
            "section_title": page.section_title,
            "section_order": page.section_order,
            "word_count": page.word_count,
            "char_count": page.char_count,
            "chunk_count": page.chunk_count,
            "metadata": page.metadata,
            "created_at": self._pages.get(page_id, {}).get("created_at", now),
            "updated_at": now,
        }

        self._url_to_page_id[page.url] = page_id
        return page_id

    async def upsert_pages_batch(self, pages: list[PageMetadata]) -> dict[str, str]:
        """Upsert multiple pages and return url->id mapping."""
        result = {}
        for page in pages:
            page_id = await self.upsert_page(page)
            result[page.url] = page_id
        return result

    async def get_page_by_url(self, url: str) -> PageMetadata | None:
        """Get a page by URL."""
        page_id = self._url_to_page_id.get(url)
        if not page_id:
            return None
        return await self.get_page_by_id(page_id)

    async def get_page_by_id(self, page_id: str) -> PageMetadata | None:
        """Get a page by ID."""
        page_data = self._pages.get(page_id)
        if not page_data:
            return None

        return PageMetadata(
            id=page_data["id"],
            source_id=page_data["source_id"],
            url=page_data["url"],
            full_content=page_data["full_content"],
            section_title=page_data.get("section_title"),
            section_order=page_data.get("section_order", 0),
            word_count=page_data.get("word_count", 0),
            char_count=page_data.get("char_count", 0),
            chunk_count=page_data.get("chunk_count", 0),
            metadata=page_data.get("metadata", {}),
        )

    async def list_pages_by_source(
        self,
        source_id: str,
        section_filter: str | None = None,
    ) -> list[PageMetadata]:
        """List all pages for a source."""
        results = []
        for page_data in self._pages.values():
            if page_data.get("source_id") != source_id:
                continue

            if section_filter and page_data.get("section_title") != section_filter:
                continue

            results.append(
                PageMetadata(
                    id=page_data["id"],
                    source_id=page_data["source_id"],
                    url=page_data["url"],
                    full_content=page_data["full_content"],
                    section_title=page_data.get("section_title"),
                    section_order=page_data.get("section_order", 0),
                    word_count=page_data.get("word_count", 0),
                    char_count=page_data.get("char_count", 0),
                    chunk_count=page_data.get("chunk_count", 0),
                    metadata=page_data.get("metadata", {}),
                )
            )

        return results

    async def delete_pages_by_source(self, source_id: str) -> int:
        """Delete all pages for a source."""
        to_delete = [
            page_id
            for page_id, page_data in self._pages.items()
            if page_data.get("source_id") == source_id
        ]

        for page_id in to_delete:
            page_data = self._pages[page_id]
            url = page_data.get("url")
            if url and url in self._url_to_page_id:
                del self._url_to_page_id[url]
            del self._pages[page_id]

        return len(to_delete)

    async def update_chunk_count(self, page_id: str, chunk_count: int) -> None:
        """Update the chunk_count for a page."""
        if page_id in self._pages:
            self._pages[page_id]["chunk_count"] = chunk_count
            self._pages[page_id]["updated_at"] = datetime.now(timezone.utc).isoformat()

    # =========================================================================
    # Utility Operations
    # =========================================================================

    async def list_unique_urls(self, source_id: str | None = None) -> list[str]:
        """List unique URLs in chunks."""
        urls = set()
        for chunk_data in self._chunks.values():
            if source_id and chunk_data.get("source_id") != source_id:
                continue
            url = chunk_data.get("url")
            if url:
                urls.add(url)
        return list(urls)

    async def health_check(self) -> bool:
        """Always healthy for in-memory implementation."""
        return True
