"""
Base Search Strategy

Implements the foundational vector similarity search that all other strategies build upon.
This is the core semantic search functionality.
"""

from typing import Any

from supabase import Client

from src.core import get_code_example_repository, get_page_repository

from ...config.logfire_config import get_logger, safe_span

logger = get_logger(__name__)

# Fixed similarity threshold for vector results
SIMILARITY_THRESHOLD = 0.05


class BaseSearchStrategy:
    """Base strategy implementing fundamental vector similarity search"""

    def __init__(
        self,
        supabase_client: Client = None,
        page_repository=None,
        code_example_repository=None,
    ):
        """Initialize with database client and/or repositories"""
        self.supabase_client = supabase_client  # Kept for backward compatibility
        self.page_repository = page_repository or get_page_repository()
        self.code_example_repository = code_example_repository or get_code_example_repository()

    async def vector_search(
        self,
        query_embedding: list[float],
        match_count: int,
        filter_metadata: dict | None = None,
        table_rpc: str = "match_archon_crawled_pages",
    ) -> list[dict[str, Any]]:
        """
        Perform basic vector similarity search.

        This is the foundational semantic search that all strategies use.

        Args:
            query_embedding: The embedding vector for the query
            match_count: Number of results to return
            filter_metadata: Optional metadata filters
            table_rpc: The RPC function to call (match_archon_crawled_pages or match_archon_code_examples)

        Returns:
            List of matching documents with similarity scores
        """
        with safe_span("base_vector_search", table=table_rpc, match_count=match_count) as span:
            try:
                # Extract source filter from metadata
                source_filter = None
                metadata_filter = None
                if filter_metadata:
                    if "source" in filter_metadata:
                        source_filter = filter_metadata["source"]
                        metadata_filter = {k: v for k, v in filter_metadata.items() if k != "source"}
                    else:
                        metadata_filter = filter_metadata

                # Use appropriate repository based on table_rpc
                if table_rpc == "match_archon_code_examples":
                    results = await self.code_example_repository.search_similar(
                        embedding=query_embedding,
                        match_count=match_count,
                        source_filter=source_filter,
                        metadata_filter=metadata_filter if metadata_filter else None,
                    )
                    # Convert CodeExampleSearchResult to dict format
                    filtered_results = []
                    for result in results:
                        if result.similarity >= SIMILARITY_THRESHOLD:
                            filtered_results.append({
                                "id": result.id,
                                "url": result.url,
                                "chunk_number": result.chunk_number,
                                "content": result.content,
                                "summary": result.summary,
                                "metadata": result.metadata,
                                "source_id": result.source_id,
                                "similarity": result.similarity,
                            })
                else:
                    # Default: match_archon_crawled_pages
                    results = await self.page_repository.search_similar(
                        embedding=query_embedding,
                        match_count=match_count,
                        source_filter=source_filter,
                        metadata_filter=metadata_filter if metadata_filter else None,
                    )
                    # Convert SearchResult to dict format
                    filtered_results = []
                    for result in results:
                        if result.similarity >= SIMILARITY_THRESHOLD:
                            filtered_results.append({
                                "id": result.id,
                                "url": result.url,
                                "chunk_number": result.chunk_number,
                                "content": result.content,
                                "metadata": result.metadata,
                                "source_id": result.source_id,
                                "page_id": result.page_id,
                                "similarity": result.similarity,
                            })

                span.set_attribute("results_found", len(filtered_results))
                span.set_attribute("results_filtered", len(results) - len(filtered_results))

                return filtered_results

            except Exception as e:
                logger.error(f"Vector search failed: {e}")
                span.set_attribute("error", str(e))
                return []
