"""
Database Metrics Service

Handles retrieval of database statistics and metrics.
"""

from datetime import datetime
from typing import Any

from src.core import (
    get_code_example_repository,
    get_page_repository,
    get_source_repository,
)

from ...config.logfire_config import safe_logfire_error, safe_logfire_info


class DatabaseMetricsService:
    """
    Service for retrieving database metrics and statistics.
    """

    def __init__(
        self,
        source_repository=None,
        page_repository=None,
        code_example_repository=None,
    ):
        """
        Initialize the database metrics service.

        Args:
            source_repository: Repository for source operations
            page_repository: Repository for page operations
            code_example_repository: Repository for code example operations
        """
        self.source_repository = source_repository or get_source_repository()
        self.page_repository = page_repository or get_page_repository()
        self.code_example_repository = code_example_repository or get_code_example_repository()

    async def get_metrics(self) -> dict[str, Any]:
        """
        Get database metrics and statistics.

        Returns:
            Dictionary containing database metrics
        """
        try:
            safe_logfire_info("Getting database metrics")

            # Get counts from various tables using repositories
            metrics = {}

            # Sources count
            metrics["sources_count"] = await self.source_repository.count_sources()

            # Crawled pages count
            metrics["pages_count"] = await self.page_repository.count_pages()

            # Code examples count
            try:
                metrics["code_examples_count"] = await self.code_example_repository.count_code_examples()
            except Exception:
                metrics["code_examples_count"] = 0

            # Add timestamp
            metrics["timestamp"] = datetime.now().isoformat()

            # Calculate additional metrics
            metrics["average_pages_per_source"] = (
                round(metrics["pages_count"] / metrics["sources_count"], 2)
                if metrics["sources_count"] > 0
                else 0
            )

            safe_logfire_info(
                f"Database metrics retrieved | sources={metrics['sources_count']} | pages={metrics['pages_count']} | code_examples={metrics['code_examples_count']}"
            )

            return metrics

        except Exception as e:
            safe_logfire_error(f"Failed to get database metrics | error={str(e)}")
            raise

    async def get_storage_statistics(self) -> dict[str, Any]:
        """
        Get storage statistics including sizes and counts by type.

        Returns:
            Dictionary containing storage statistics
        """
        try:
            stats = {}

            # Get all sources and process for statistics
            all_sources = await self.source_repository.get_all_sources()

            # Get knowledge type distribution from metadata
            if all_sources:
                type_counts: dict[str, int] = {}
                for source in all_sources:
                    ktype = source.metadata.get("knowledge_type", "unknown") if source.metadata else "unknown"
                    type_counts[ktype] = type_counts.get(ktype, 0) + 1
                stats["knowledge_type_distribution"] = type_counts

            # Get recent sources (sorted by created_at, limit 5)
            sorted_sources = sorted(
                [s for s in all_sources if s.created_at],
                key=lambda s: s.created_at,
                reverse=True,
            )[:5]

            stats["recent_sources"] = [
                {
                    "source_id": s.source_id,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                }
                for s in sorted_sources
            ]

            return stats

        except Exception as e:
            safe_logfire_error(f"Failed to get storage statistics | error={str(e)}")
            return {}
