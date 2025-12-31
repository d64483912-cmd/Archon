"""
CodeExample model - Represents a code example stored in archon_code_examples.

This model supports multi-dimensional embeddings (384, 768, 1024, 1536, 3072 dimensions)
and stores extracted code snippets with summaries for code-specific RAG search.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CodeExample(BaseModel):
    """
    A code example with embedding for vector search.

    This represents a code snippet extracted from documentation,
    stored with its summary and embedding for code-specific search.

    Attributes:
        id: Unique identifier (BIGSERIAL from database)
        source_id: Foreign key to archon_sources
        url: Source URL of the document
        chunk_number: Position of this code block within the document
        content: The actual code content
        summary: AI-generated summary of the code
        metadata: Flexible JSONB data (language, tags, etc.)
        llm_chat_model: LLM model used for summary generation
        embedding_model: Model used for embedding
        embedding_dimension: Dimension of the embedding vector
        embedding_384: 384-dim embedding vector
        embedding_768: 768-dim embedding vector
        embedding_1024: 1024-dim embedding vector
        embedding_1536: 1536-dim embedding vector
        embedding_3072: 3072-dim embedding vector
        created_at: Timestamp when record was created
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: int | None = Field(default=None, description="BIGSERIAL primary key")
    source_id: str = Field(..., description="Foreign key to archon_sources")
    url: str = Field(..., description="Source URL")
    chunk_number: int = Field(default=0, description="Code block position in document")
    content: str = Field(..., description="Code content")
    summary: str = Field(..., description="Code summary")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Flexible metadata")

    # Model tracking
    llm_chat_model: str | None = Field(default=None, description="LLM model for summary")
    embedding_model: str | None = Field(default=None, description="Embedding model used")
    embedding_dimension: int | None = Field(default=None, description="Embedding dimension")

    # Multi-dimensional embedding support
    embedding_384: list[float] | None = Field(default=None, description="384-dim embedding")
    embedding_768: list[float] | None = Field(default=None, description="768-dim embedding")
    embedding_1024: list[float] | None = Field(default=None, description="1024-dim embedding")
    embedding_1536: list[float] | None = Field(default=None, description="1536-dim embedding")
    embedding_3072: list[float] | None = Field(default=None, description="3072-dim embedding")

    created_at: datetime | None = Field(default=None, description="Creation timestamp")

    def get_active_embedding(self) -> list[float] | None:
        """
        Get the active embedding based on embedding_dimension.

        Returns the embedding from the appropriate column based on
        the configured dimension.
        """
        if self.embedding_dimension == 384 and self.embedding_384:
            return self.embedding_384
        elif self.embedding_dimension == 768 and self.embedding_768:
            return self.embedding_768
        elif self.embedding_dimension == 1024 and self.embedding_1024:
            return self.embedding_1024
        elif self.embedding_dimension == 1536 and self.embedding_1536:
            return self.embedding_1536
        elif self.embedding_dimension == 3072 and self.embedding_3072:
            return self.embedding_3072
        return None

    def to_insert_dict(self, embedding_column: str | None = None) -> dict[str, Any]:
        """
        Convert to dictionary for database insertion.

        Args:
            embedding_column: Specific column for embedding (e.g., 'embedding_1536')
                            If None, uses dimension-specific column

        Returns:
            Dictionary ready for database insertion
        """
        data = {
            "source_id": self.source_id,
            "url": self.url,
            "chunk_number": self.chunk_number,
            "content": self.content,
            "summary": self.summary,
            "metadata": self.metadata,
        }

        if self.llm_chat_model:
            data["llm_chat_model"] = self.llm_chat_model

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
                data[f"embedding_{self.embedding_dimension}"] = embedding

        return data

    @classmethod
    def from_db_row(cls, row: dict[str, Any]) -> "CodeExample":
        """
        Create CodeExample from database row.

        Args:
            row: Database row as dictionary

        Returns:
            CodeExample instance
        """
        return cls(
            id=row.get("id"),
            source_id=row.get("source_id", ""),
            url=row.get("url", ""),
            chunk_number=row.get("chunk_number", 0),
            content=row.get("content", ""),
            summary=row.get("summary", ""),
            metadata=row.get("metadata", {}),
            llm_chat_model=row.get("llm_chat_model"),
            embedding_model=row.get("embedding_model"),
            embedding_dimension=row.get("embedding_dimension"),
            embedding_384=row.get("embedding_384"),
            embedding_768=row.get("embedding_768"),
            embedding_1024=row.get("embedding_1024"),
            embedding_1536=row.get("embedding_1536"),
            embedding_3072=row.get("embedding_3072"),
            created_at=row.get("created_at"),
        )


class CodeExampleSearchResult(BaseModel):
    """
    Search result from code example vector search.

    Contains the code example data plus similarity score.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Code example ID")
    source_id: str = Field(..., description="Source ID")
    url: str = Field(..., description="Source URL")
    chunk_number: int = Field(default=0, description="Code block position")
    content: str = Field(..., description="Code content")
    summary: str = Field(..., description="Code summary")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Metadata")
    similarity: float = Field(..., description="Similarity score (0-1)")

    @classmethod
    def from_rpc_result(cls, row: dict[str, Any]) -> "CodeExampleSearchResult":
        """Create from RPC function result."""
        return cls(
            id=row.get("id", 0),
            source_id=row.get("source_id", ""),
            url=row.get("url", ""),
            chunk_number=row.get("chunk_number", 0),
            content=row.get("content", ""),
            summary=row.get("summary", ""),
            metadata=row.get("metadata", {}),
            similarity=float(row.get("similarity", 0.0)),
        )

    @classmethod
    def from_postgres_row(cls, row: dict[str, Any], similarity: float) -> "CodeExampleSearchResult":
        """Create from PostgreSQL row with separate similarity."""
        return cls(
            id=row.get("id", 0),
            source_id=row.get("source_id", ""),
            url=row.get("url", ""),
            chunk_number=row.get("chunk_number", 0),
            content=row.get("content", ""),
            summary=row.get("summary", ""),
            metadata=row.get("metadata", {}),
            similarity=similarity,
        )
