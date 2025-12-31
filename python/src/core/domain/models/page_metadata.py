"""
PageMetadata model - Represents a full page stored in archon_page_metadata.

This model stores complete documentation pages BEFORE chunking,
enabling agents to retrieve full context when needed.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PageMetadata(BaseModel):
    """
    A complete documentation page with full content.

    This represents the parent record for CrawledPage chunks.
    Full content is preserved here for agent retrieval of complete pages.

    Attributes:
        id: Unique identifier (UUID from database)
        source_id: Foreign key to archon_sources
        url: Source URL of the page
        full_content: Complete markdown content of the page
        section_title: Title for llms-full.txt sections (optional)
        section_order: Order for llms-full.txt sections
        word_count: Number of words in full_content
        char_count: Number of characters in full_content
        chunk_count: Number of chunks this page was split into
        metadata: Flexible JSONB data (knowledge_type, tags, page_type, etc.)
        created_at: Timestamp when record was created
        updated_at: Timestamp of last update
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: str | None = Field(default=None, description="UUID primary key")
    source_id: str = Field(..., description="Foreign key to archon_sources")
    url: str = Field(..., description="Source URL")
    full_content: str = Field(..., description="Complete markdown content")

    # Section support for llms-full.txt parsing
    section_title: str | None = Field(default=None, description="Section title")
    section_order: int = Field(default=0, description="Section order")

    # Content statistics
    word_count: int = Field(default=0, description="Word count")
    char_count: int = Field(default=0, description="Character count")
    chunk_count: int = Field(default=0, description="Number of chunks created")

    # Flexible metadata
    metadata: dict[str, Any] = Field(default_factory=dict, description="Flexible metadata")

    # Timestamps
    created_at: datetime | None = Field(default=None, description="Creation timestamp")
    updated_at: datetime | None = Field(default=None, description="Last update timestamp")

    def to_insert_dict(self) -> dict[str, Any]:
        """
        Convert to dictionary for database insertion.

        Returns:
            Dictionary ready for Supabase/PostgreSQL insertion
        """
        data = {
            "source_id": self.source_id,
            "url": self.url,
            "full_content": self.full_content,
            "section_order": self.section_order,
            "word_count": self.word_count,
            "char_count": self.char_count,
            "chunk_count": self.chunk_count,
            "metadata": self.metadata,
        }

        if self.section_title:
            data["section_title"] = self.section_title

        return data

    @classmethod
    def from_crawl_result(
        cls,
        url: str,
        markdown: str,
        source_id: str,
        knowledge_type: str = "documentation",
        tags: list[str] | None = None,
        crawl_type: str = "url",
    ) -> "PageMetadata":
        """
        Create PageMetadata from a crawl result.

        Args:
            url: Source URL
            markdown: Full markdown content
            source_id: Source ID
            knowledge_type: Type of knowledge (documentation, api, guide, etc.)
            tags: Optional tags
            crawl_type: Type of crawl performed

        Returns:
            PageMetadata instance ready for insertion
        """
        return cls(
            source_id=source_id,
            url=url,
            full_content=markdown,
            word_count=len(markdown.split()),
            char_count=len(markdown),
            metadata={
                "knowledge_type": knowledge_type,
                "crawl_type": crawl_type,
                "page_type": "documentation",
                "tags": tags or [],
            },
        )
