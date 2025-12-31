"""
Source model - Represents a knowledge source in archon_sources.

This model represents a crawled website, uploaded document, or other
knowledge source. It is the parent entity for CrawledPage and CodeExample.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Source(BaseModel):
    """
    A knowledge source (website, document, etc.).

    This represents an entry in archon_sources table. Multiple CrawledPage
    and CodeExample instances may reference the same source via source_id.

    Attributes:
        source_id: Unique identifier (user-provided or generated)
        source_url: Original URL or file path
        source_display_name: Optional display name for the source
        title: Human-readable title
        summary: Brief description of the source content
        metadata: Flexible JSONB data (knowledge_type, tags, etc.)
        total_word_count: Total words across all pages
        update_frequency: Days between re-crawls
        created_at: Timestamp when record was created
        updated_at: Timestamp when record was last updated
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    source_id: str = Field(..., description="Unique source identifier")
    source_url: str | None = Field(default=None, description="Original URL or file path")
    source_display_name: str | None = Field(default=None, description="Display name")
    title: str | None = Field(default=None, description="Human-readable title")
    summary: str | None = Field(default=None, description="Brief description")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Flexible metadata")
    total_word_count: int = Field(default=0, description="Total words across all pages")
    update_frequency: int = Field(default=7, description="Days between re-crawls")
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
            "metadata": self.metadata,
            "total_word_count": self.total_word_count,
            "update_frequency": self.update_frequency,
        }

        if self.source_url:
            data["source_url"] = self.source_url

        if self.source_display_name:
            data["source_display_name"] = self.source_display_name

        if self.title:
            data["title"] = self.title

        if self.summary:
            data["summary"] = self.summary

        return data

    @classmethod
    def from_db_row(cls, row: dict[str, Any]) -> "Source":
        """
        Create Source from database row.

        Args:
            row: Database row as dictionary

        Returns:
            Source instance
        """
        return cls(
            source_id=row.get("source_id", ""),
            source_url=row.get("source_url"),
            source_display_name=row.get("source_display_name"),
            title=row.get("title"),
            summary=row.get("summary"),
            metadata=row.get("metadata", {}),
            total_word_count=row.get("total_word_count", row.get("total_words", 0)),
            update_frequency=row.get("update_frequency", 7),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )
