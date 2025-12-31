"""
Knowledge Item Service

Handles all knowledge item CRUD operations and data transformations.
Uses repository pattern for database abstraction.
"""

from typing import Any

from src.core import (
    ICodeExampleRepository,
    IPageRepository,
    ISourceRepository,
    get_code_example_repository,
    get_page_repository,
    get_source_repository,
)

from ...config.logfire_config import safe_logfire_error, safe_logfire_info


class KnowledgeItemService:
    """
    Service for managing knowledge items including listing, filtering, updating, and deletion.
    Uses abstracted repositories for database operations.
    """

    def __init__(
        self,
        supabase_client=None,  # Kept for backward compatibility during migration
        source_repository: ISourceRepository | None = None,
        page_repository: IPageRepository | None = None,
        code_example_repository: ICodeExampleRepository | None = None,
    ):
        """
        Initialize the knowledge item service.

        Args:
            supabase_client: Legacy Supabase client (deprecated, kept for compatibility)
            source_repository: Repository for source operations
            page_repository: Repository for page/chunk operations
            code_example_repository: Repository for code example operations
        """
        # Use injected repositories or get from container
        self._source_repo = source_repository or get_source_repository()
        self._page_repo = page_repository or get_page_repository()
        self._code_example_repo = code_example_repository or get_code_example_repository()

    async def list_items(
        self,
        page: int = 1,
        per_page: int = 20,
        knowledge_type: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        """
        List knowledge items with pagination and filtering.

        Args:
            page: Page number (1-based)
            per_page: Items per page
            knowledge_type: Filter by knowledge type
            search: Search term for filtering

        Returns:
            Dict containing items, pagination info, and total count
        """
        try:
            # Get filtered sources using repository
            sources = await self._source_repo.search_sources(
                query=search,
                knowledge_type=knowledge_type,
            )

            total = len(sources)

            # Apply pagination in memory
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            paginated_sources = sources[start_idx:end_idx]

            # Get source IDs for batch queries
            source_ids = [source.source_id for source in paginated_sources]

            safe_logfire_info(f"Source IDs for batch query: {source_ids}")

            # Batch fetch related data
            first_urls: dict[str, str] = {}
            code_example_counts: dict[str, int] = {}
            chunk_counts: dict[str, int] = {}

            if source_ids:
                # Batch fetch first URLs using page repository
                for source_id in source_ids:
                    pages = await self._page_repo.list_pages_by_source(source_id)
                    if pages:
                        first_urls[source_id] = pages[0].url

                # Get code example counts per source
                for source_id in source_ids:
                    count = await self._code_example_repo.count(source_id)
                    code_example_counts[source_id] = count

                # Get chunk counts using page repository
                for source_id in source_ids:
                    chunk_count = await self._page_repo.count_chunks(source_id)
                    chunk_counts[source_id] = chunk_count

                safe_logfire_info(f"Code example counts: {code_example_counts}")

            # Transform sources to items with batched data
            items = []
            for source in paginated_sources:
                source_id = source.source_id
                source_metadata = source.metadata or {}

                # Use the original source_url from the source record
                source_url = source.source_url
                if source_url:
                    display_url = source_url
                else:
                    display_url = first_urls.get(source_id, f"source://{source_id}")

                code_examples_count = code_example_counts.get(source_id, 0)
                chunks_count = chunk_counts.get(source_id, 0)

                # Determine source type
                source_type = self._determine_source_type(source_metadata, display_url)

                item = {
                    "id": source_id,
                    "title": source.title or source.summary or "Untitled",
                    "url": display_url,
                    "source_id": source_id,
                    "source_type": source_type,
                    "code_examples": [{"count": code_examples_count}]
                    if code_examples_count > 0
                    else [],
                    "metadata": {
                        "knowledge_type": source_metadata.get("knowledge_type", "technical"),
                        "tags": source_metadata.get("tags", []),
                        "source_type": source_type,
                        "status": "active",
                        "description": source_metadata.get("description", source.summary or ""),
                        "chunks_count": chunks_count,
                        "word_count": source.total_word_count,
                        "estimated_pages": round(source.total_word_count / 250, 1),
                        "pages_tooltip": f"{round(source.total_word_count / 250, 1)} pages ({source.total_word_count:,} words)",
                        "last_scraped": source.updated_at.isoformat() if source.updated_at else None,
                        "file_name": source_metadata.get("file_name"),
                        "file_type": source_metadata.get("file_type"),
                        "update_frequency": source.update_frequency,
                        "code_examples_count": code_examples_count,
                        **source_metadata,
                    },
                    "created_at": source.created_at.isoformat() if source.created_at else None,
                    "updated_at": source.updated_at.isoformat() if source.updated_at else None,
                }
                items.append(item)

            safe_logfire_info(
                f"Knowledge items retrieved | total={total} | page={page} | filtered_count={len(items)}"
            )

            return {
                "items": items,
                "total": total,
                "page": page,
                "per_page": per_page,
                "pages": (total + per_page - 1) // per_page,
            }

        except Exception as e:
            safe_logfire_error(f"Failed to list knowledge items | error={str(e)}")
            raise

    async def get_item(self, source_id: str) -> dict[str, Any] | None:
        """
        Get a single knowledge item by source ID.

        Args:
            source_id: The source ID to retrieve

        Returns:
            Knowledge item dict or None if not found
        """
        try:
            safe_logfire_info(f"Getting knowledge item | source_id={source_id}")

            # Get the source record
            source = await self._source_repo.get_source_by_id(source_id)

            if not source:
                return None

            # Transform the source to item format
            item = await self._transform_source_to_item(source)
            return item

        except Exception as e:
            safe_logfire_error(
                f"Failed to get knowledge item | error={str(e)} | source_id={source_id}"
            )
            return None

    async def update_item(
        self, source_id: str, updates: dict[str, Any]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Update a knowledge item's metadata.

        Args:
            source_id: The source ID to update
            updates: Dictionary of fields to update

        Returns:
            Tuple of (success, result)
        """
        try:
            safe_logfire_info(
                f"Updating knowledge item | source_id={source_id} | updates={updates}"
            )

            # Prepare update data
            update_data: dict[str, Any] = {}

            # Handle title updates
            if "title" in updates:
                update_data["title"] = updates["title"]

            # Handle metadata updates
            metadata_fields = [
                "description",
                "knowledge_type",
                "tags",
                "status",
                "update_frequency",
                "group_name",
            ]
            metadata_updates = {k: v for k, v in updates.items() if k in metadata_fields}

            if metadata_updates:
                # Get current source to merge metadata
                current_source = await self._source_repo.get_source_by_id(source_id)
                if current_source:
                    current_metadata = current_source.metadata or {}
                    current_metadata.update(metadata_updates)
                    update_data["metadata"] = current_metadata
                else:
                    update_data["metadata"] = metadata_updates

            # Perform the update
            result = await self._source_repo.update_source(source_id, update_data)

            if result:
                safe_logfire_info(f"Knowledge item updated successfully | source_id={source_id}")
                return True, {
                    "success": True,
                    "message": f"Successfully updated knowledge item {source_id}",
                    "source_id": source_id,
                }
            else:
                safe_logfire_error(f"Knowledge item not found | source_id={source_id}")
                return False, {"error": f"Knowledge item {source_id} not found"}

        except Exception as e:
            safe_logfire_error(
                f"Failed to update knowledge item | error={str(e)} | source_id={source_id}"
            )
            return False, {"error": str(e)}

    async def get_available_sources(self) -> dict[str, Any]:
        """
        Get all available sources with their details.

        Returns:
            Dict containing sources list and count
        """
        try:
            # Get all sources using repository
            sources = await self._source_repo.get_all_sources()

            # Format the sources
            formatted_sources = []
            for source in sources:
                formatted_sources.append({
                    "source_id": source.source_id,
                    "title": source.title or source.summary or "Untitled",
                    "summary": source.summary,
                    "metadata": source.metadata or {},
                    "total_words": source.total_word_count,
                    "update_frequency": source.update_frequency,
                    "created_at": source.created_at.isoformat() if source.created_at else None,
                    "updated_at": source.updated_at.isoformat() if source.updated_at else None,
                })

            return {"success": True, "sources": formatted_sources, "count": len(formatted_sources)}

        except Exception as e:
            safe_logfire_error(f"Failed to get available sources | error={str(e)}")
            return {"success": False, "error": str(e), "sources": [], "count": 0}

    async def _get_all_sources(self) -> list[dict[str, Any]]:
        """Get all sources from the database."""
        result = await self.get_available_sources()
        return result.get("sources", [])

    async def _transform_source_to_item(self, source) -> dict[str, Any]:
        """
        Transform a source record into a knowledge item with enriched data.

        Args:
            source: The Source domain model

        Returns:
            Transformed knowledge item
        """
        source_metadata = source.metadata or {}
        source_id = source.source_id

        # Get first page URL
        first_page_url = await self._get_first_page_url(source_id)

        # Determine source type
        source_type = self._determine_source_type(source_metadata, first_page_url)

        # Get code examples
        code_examples = await self._get_code_examples(source_id)

        # Get chunks count
        chunks_count = await self._get_chunks_count(source_id)

        return {
            "id": source_id,
            "title": source.title or source.summary or "Untitled",
            "url": first_page_url,
            "source_id": source_id,
            "code_examples": code_examples,
            "metadata": {
                **source_metadata,
                "knowledge_type": source_metadata.get("knowledge_type", "technical"),
                "tags": source_metadata.get("tags", []),
                "source_type": source_type,
                "status": "active",
                "description": source_metadata.get("description", source.summary or ""),
                "chunks_count": chunks_count,
                "word_count": source.total_word_count,
                "estimated_pages": round(source.total_word_count / 250, 1),
                "pages_tooltip": f"{round(source.total_word_count / 250, 1)} pages ({source.total_word_count:,} words)",
                "last_scraped": source.updated_at.isoformat() if source.updated_at else None,
                "file_name": source_metadata.get("file_name"),
                "file_type": source_metadata.get("file_type"),
                "update_frequency": source.update_frequency,
                "code_examples_count": len(code_examples),
            },
            "created_at": source.created_at.isoformat() if source.created_at else None,
            "updated_at": source.updated_at.isoformat() if source.updated_at else None,
        }

    async def _get_first_page_url(self, source_id: str) -> str:
        """Get the first page URL for a source."""
        try:
            pages = await self._page_repo.list_pages_by_source(source_id)
            if pages:
                return pages[0].url
        except Exception:
            pass

        return f"source://{source_id}"

    async def _get_code_examples(self, source_id: str) -> list[dict[str, Any]]:
        """Get code examples for a source."""
        try:
            examples = await self._code_example_repo.get_by_source(source_id)
            return [
                {
                    "id": example.id,
                    "content": example.content,
                    "summary": example.summary,
                    "metadata": example.metadata,
                }
                for example in examples
            ]
        except Exception:
            return []

    def _determine_source_type(self, metadata: dict[str, Any], url: str) -> str:
        """Determine the source type from metadata or URL pattern."""
        stored_source_type = metadata.get("source_type")
        if stored_source_type:
            return stored_source_type

        # Legacy fallback - check URL pattern
        return "file" if url.startswith("file://") else "url"

    def _filter_by_search(self, items: list[dict[str, Any]], search: str) -> list[dict[str, Any]]:
        """Filter items by search term."""
        search_lower = search.lower()
        return [
            item
            for item in items
            if search_lower in item["title"].lower()
            or search_lower in item["metadata"].get("description", "").lower()
            or any(search_lower in tag.lower() for tag in item["metadata"].get("tags", []))
        ]

    def _filter_by_knowledge_type(
        self, items: list[dict[str, Any]], knowledge_type: str
    ) -> list[dict[str, Any]]:
        """Filter items by knowledge type."""
        return [item for item in items if item["metadata"].get("knowledge_type") == knowledge_type]

    async def _get_chunks_count(self, source_id: str) -> int:
        """Get the actual number of chunks for a source."""
        try:
            return await self._page_repo.count_chunks(source_id)
        except Exception as e:
            safe_logfire_info(f"Failed to get chunk count for {source_id}: {e}")
            return 0
