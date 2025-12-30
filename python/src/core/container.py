"""
Dependency Injection Container.

Manages singleton instances of repositories and services.
Allows runtime switching between backends via REPOSITORY_TYPE env var.

Usage:
    from src.core import get_page_repository

    repository = get_page_repository()
    results = await repository.search_similar(embedding)

Testing:
    from src.core import override_repository, reset
    from src.core.infrastructure.memory import InMemoryPageRepository

    override_repository(InMemoryPageRepository())
    # ... run tests ...
    reset()

Configuration:
    Set REPOSITORY_TYPE environment variable:
    - "supabase" (default): Use Supabase backend
    - "postgres": Use PostgreSQL with pgvector
    - "memory": Use in-memory (for testing)
"""

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .domain.interfaces import IEmbeddingService, IPageRepository

# Singleton instances
_repository_instance: "IPageRepository | None" = None
_embedding_service_instance: "IEmbeddingService | None" = None

# Override instances for testing
_repository_override: "IPageRepository | None" = None
_embedding_service_override: "IEmbeddingService | None" = None


def get_repository_type() -> str:
    """
    Get the configured repository type from environment.

    Returns:
        Repository type: 'supabase', 'postgres', or 'memory'
    """
    return os.getenv("REPOSITORY_TYPE", "supabase").lower()


def get_page_repository() -> "IPageRepository":
    """
    Get the page repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        IPageRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _repository_instance

    # Check for test override first
    if _repository_override is not None:
        return _repository_override

    # Return cached instance if available
    if _repository_instance is not None:
        return _repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.page_repository import SupabasePageRepository

        _repository_instance = SupabasePageRepository()
    elif repo_type == "postgres":
        raise NotImplementedError(
            "PostgresPageRepository is not yet implemented. "
            "Use 'supabase' or 'memory' for REPOSITORY_TYPE, "
            "or contribute the implementation at: "
            "python/src/core/infrastructure/postgres/page_repository.py"
        )
    elif repo_type == "memory":
        from .infrastructure.memory.page_repository import InMemoryPageRepository

        _repository_instance = InMemoryPageRepository()
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _repository_instance


def get_embedding_service() -> "IEmbeddingService":
    """
    Get the embedding service instance.

    Creates a singleton instance. Test overrides take precedence.

    Returns:
        IEmbeddingService implementation
    """
    global _embedding_service_instance

    # Check for test override first
    if _embedding_service_override is not None:
        return _embedding_service_override

    # Return cached instance if available
    if _embedding_service_instance is not None:
        return _embedding_service_instance

    # Default to MockEmbeddingService for testing/development
    # Production systems should use override_embedding_service() with real provider
    from .infrastructure.memory.mock_embedding_service import MockEmbeddingService

    _embedding_service_instance = MockEmbeddingService()
    return _embedding_service_instance


def override_repository(repository: "IPageRepository") -> None:
    """
    Override the repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _repository_override
    _repository_override = repository


def override_embedding_service(service: "IEmbeddingService") -> None:
    """
    Override the embedding service for testing.

    Args:
        service: Embedding service instance to use
    """
    global _embedding_service_override
    _embedding_service_override = service


def reset() -> None:
    """
    Reset all instances and overrides.

    Call this in test teardown to ensure clean state.
    Also clears REPOSITORY_TYPE env var to prevent test pollution.
    """
    global _repository_instance, _embedding_service_instance
    global _repository_override, _embedding_service_override

    _repository_instance = None
    _embedding_service_instance = None
    _repository_override = None
    _embedding_service_override = None

    # Clear environment variable to prevent test pollution
    os.environ.pop("REPOSITORY_TYPE", None)


def configure(
    repository_type: str | None = None,
    force_reinit: bool = False,
) -> None:
    """
    Configure the container.

    Args:
        repository_type: Override repository type (sets env var)
        force_reinit: Force reinitialization of instances
    """
    if repository_type:
        os.environ["REPOSITORY_TYPE"] = repository_type

    if force_reinit:
        global _repository_instance, _embedding_service_instance
        _repository_instance = None
        _embedding_service_instance = None
