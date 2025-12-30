"""
CrawledPage model - Represents a document chunk stored in archon_crawled_pages.

This model supports multi-dimensional embeddings (768, 1024, 1536, 3072 dimensions)
and is linked to PageMetadata via page_id for full document context.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrawledPage(BaseModel):
    """
    A document chunk with embedding for vector search.

    This represents a single chunk from a crawled documentation page.
    Multiple CrawledPage instances may share the same page_id, linking
    them to their parent PageMetadata.

    Attributes:
        id: Unique identifier (UUID from database)
        source_id: Foreign key to archon_sources
        page_id: Foreign key to archon_page_metadata (optional)
        url: Source URL of the document
        chunk_number: Position of this chunk within the document
        content: The actual text content of the chunk
        metadata: Flexible JSONB data (knowledge_type, tags, etc.)
        embedding_model: Model used for embedding (e.g., 'text-embedding-3-small')
        embedding_dimension: Dimension of the embedding vector
        embedding: The actual embedding vector (dimension varies)
        created_at: Timestamp when record was created
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: str | None = Field(default=None, description="UUID primary key")
    source_id: str = Field(..., description="Foreign key to archon_sources")
    page_id: str | None = Field(default=None, description="Foreign key to archon_page_metadata")
    url: str = Field(..., description="Source URL")
    chunk_number: int = Field(default=0, description="Chunk position in document")
    content: str = Field(..., description="Text content of the chunk")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Flexible metadata")

    # Embedding fields
    embedding_model: str | None = Field(default=None, description="Model used for embedding")
    embedding_dimension: int | None = Field(default=None, description="Embedding dimension")
    embedding: list[float] | None = Field(default=None, description="Embedding vector")

    # Multi-dimensional embedding support
    embedding_768: list[float] | None = Field(default=None, description="768-dim embedding")
    embedding_1024: list[float] | None = Field(default=None, description="1024-dim embedding")
    embedding_1536: list[float] | None = Field(default=None, description="1536-dim embedding")
    embedding_3072: list[float] | None = Field(default=None, description="3072-dim embedding")

    created_at: datetime | None = Field(default=None, description="Creation timestamp")

    def get_active_embedding(self) -> list[float] | None:
        """
        Get the active embedding based on embedding_dimension.

        Returns the embedding from the appropriate column based on
        the configured dimension, or the generic embedding field.
        """
        if self.embedding_dimension == 768 and self.embedding_768:
            return self.embedding_768
        elif self.embedding_dimension == 1024 and self.embedding_1024:
            return self.embedding_1024
        elif self.embedding_dimension == 1536 and self.embedding_1536:
            return self.embedding_1536
        elif self.embedding_dimension == 3072 and self.embedding_3072:
            return self.embedding_3072
        return self.embedding

    def to_insert_dict(self, embedding_column: str | None = None) -> dict[str, Any]:
        """
        Convert to dictionary for database insertion.

        Args:
            embedding_column: Specific column for embedding (e.g., 'embedding_1536')
                            If None, uses 'embedding'

        Returns:
            Dictionary ready for Supabase/PostgreSQL insertion
        """
        data = {
            "source_id": self.source_id,
            "url": self.url,
            "chunk_number": self.chunk_number,
            "content": self.content,
            "metadata": self.metadata,
        }

        if self.page_id:
            data["page_id"] = self.page_id

        if self.embedding_model:
            data["embedding_model"] = self.embedding_model

        if self.embedding_dimension:
            data["embedding_dimension"] = self.embedding_dimension

        # Set embedding in appropriate column
        embedding = self.get_active_embedding()
        if embedding:
            if embedding_column and embedding_column.startswith("embedding_"):
                data[embedding_column] = embedding
            elif self.embedding_dimension:
                # Use dimension-specific column when dimension is known
                data[f"embedding_{self.embedding_dimension}"] = embedding
            # Note: Generic 'embedding' column does not exist in schema
            # Only dimension-specific columns are supported

        return data
