"""
Core module for database abstraction layer.

This module provides a clean architecture for database operations,
enabling switching between Supabase, PostgreSQL, and in-memory backends.

Architecture:
    - domain/models: Pydantic data models (CrawledPage, PageMetadata, SearchResult)
    - domain/interfaces: Abstract repository and service interfaces
    - infrastructure: Concrete implementations (Supabase, Postgres, Memory)
    - container: Dependency injection container

Usage:
    from src.core import get_page_repository, get_embedding_service

    repository = get_page_repository()
    results = await repository.search_similar(embedding, match_count=10)
"""

from .container import (
    configure,
    get_code_example_repository,
    get_embedding_service,
    get_migration_repository,
    get_page_repository,
    get_project_repository,
    get_project_source_repository,
    get_prompt_repository,
    get_settings_repository,
    get_source_repository,
    get_task_repository,
    get_version_repository,
    override_code_example_repository,
    override_embedding_service,
    override_project_repository,
    override_project_source_repository,
    override_repository,
    override_settings_repository,
    override_source_repository,
    override_task_repository,
    override_version_repository,
    reset,
)
from .domain import (
    CodeExample,
    CodeExampleSearchResult,
    CrawledPage,
    DocumentVersion,
    ICodeExampleRepository,
    IEmbeddingService,
    IPageRepository,
    IProjectRepository,
    IProjectSourceRepository,
    ISettingsRepository,
    ISourceRepository,
    ITaskRepository,
    IVersionRepository,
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
    # Domain Models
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
    # Container functions
    "get_migration_repository",
    "get_page_repository",
    "get_project_repository",
    "get_project_source_repository",
    "get_prompt_repository",
    "get_settings_repository",
    "get_source_repository",
    "get_task_repository",
    "get_version_repository",
    "get_code_example_repository",
    "get_embedding_service",
    "configure",
    "reset",
    "override_repository",
    "override_project_repository",
    "override_project_source_repository",
    "override_settings_repository",
    "override_source_repository",
    "override_task_repository",
    "override_version_repository",
    "override_code_example_repository",
    "override_embedding_service",
]
