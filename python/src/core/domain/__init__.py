"""
Domain layer - Models and Interfaces.

This layer defines the core business entities and contracts.
It has NO dependencies on infrastructure or external services.
"""

from .interfaces import (
    ICodeExampleRepository,
    IEmbeddingService,
    IPageRepository,
    IProjectRepository,
    IProjectSourceRepository,
    ISettingsRepository,
    ISourceRepository,
    ITaskRepository,
    IVersionRepository,
)
from .models import (
    CodeExample,
    CodeExampleSearchResult,
    CrawledPage,
    DocumentVersion,
    PageMetadata,
    Project,
    ProjectSource,
    SearchResult,
    Setting,
    Source,
    Task,
    TaskStatus,
)

__all__ = [
    # Models
    "CrawledPage",
    "DocumentVersion",
    "PageMetadata",
    "Project",
    "ProjectSource",
    "SearchResult",
    "Setting",
    "Source",
    "Task",
    "TaskStatus",
    "CodeExample",
    "CodeExampleSearchResult",
    # Interfaces
    "IPageRepository",
    "IProjectRepository",
    "IProjectSourceRepository",
    "ISettingsRepository",
    "ISourceRepository",
    "ITaskRepository",
    "IVersionRepository",
    "ICodeExampleRepository",
    "IEmbeddingService",
]
