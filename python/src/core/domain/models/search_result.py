"""
SearchResult model - Represents a vector search result with similarity score.

This model wraps CrawledPage data with search-specific metadata
like similarity scores and reranking information.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SearchResult(BaseModel):
    """
    A search result from vector similarity search.

    Contains the matched content along with similarity score
    and optional reranking metadata.

    Attributes:
        id: Unique identifier of the matched chunk
        url: Source URL
        content: Text content of the matched chunk
        chunk_number: Position of chunk in original document
        metadata: Original metadata from CrawledPage
        similarity: Cosine similarity score (0-1)
        rerank_score: Optional score from reranking model
        page_id: Optional link to full page metadata
        source_id: Source identifier
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: str | None = Field(default=None, description="Chunk ID")
    url: str = Field(..., description="Source URL")
    content: str = Field(..., description="Matched content")
    chunk_number: int = Field(default=0, description="Chunk position")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Chunk metadata")

    # Search scores
    similarity: float = Field(default=0.0, description="Vector similarity score (0-1)")
    rerank_score: float | None = Field(default=None, description="Reranking score")
    match_type: str | None = Field(default=None, description="Match type for hybrid search (vector/text/both)")

    # References
    page_id: str | None = Field(default=None, description="Link to full page")
    source_id: str | None = Field(default=None, description="Source identifier")

    @classmethod
    def from_rpc_result(cls, result: dict[str, Any]) -> "SearchResult":
        """
        Create SearchResult from Supabase RPC response.

        Args:
            result: Dictionary from match_archon_crawled_pages RPC

        Returns:
            SearchResult instance
        """
        # Convert id to string (database returns int, model expects str)
        raw_id = result.get("id")
        str_id = str(raw_id) if raw_id is not None else None

        return cls(
            id=str_id,
            url=result.get("url", ""),
            content=result.get("content", ""),
            chunk_number=result.get("chunk_number", 0),
            metadata=result.get("metadata", {}),
            similarity=float(result.get("similarity", 0.0)),
            match_type=result.get("match_type"),
            page_id=result.get("page_id"),
            source_id=result.get("source_id"),
        )

    @classmethod
    def from_postgres_row(cls, row: dict[str, Any], similarity: float) -> "SearchResult":
        """
        Create SearchResult from PostgreSQL query result.

        Args:
            row: Row from PostgreSQL query
            similarity: Calculated similarity score

        Returns:
            SearchResult instance
        """
        # Convert id to string, preserving None (consistent with from_rpc_result)
        raw_id = row.get("id")
        str_id = str(raw_id) if raw_id is not None else None

        return cls(
            id=str_id,
            url=row.get("url", ""),
            content=row.get("content", ""),
            chunk_number=row.get("chunk_number", 0),
            metadata=row.get("metadata", {}),
            similarity=similarity,
            page_id=row.get("page_id"),
            source_id=row.get("source_id"),
        )

    def with_rerank_score(self, score: float) -> "SearchResult":
        """
        Return a copy with rerank_score set.

        Args:
            score: Reranking score from reranking model

        Returns:
            New SearchResult with rerank_score
        """
        return self.model_copy(update={"rerank_score": score})
