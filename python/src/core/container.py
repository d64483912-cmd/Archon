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
    from .domain.interfaces import (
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

# Singleton instances
_repository_instance: "IPageRepository | None" = None
_source_repository_instance: "ISourceRepository | None" = None
_code_example_repository_instance: "ICodeExampleRepository | None" = None
_project_repository_instance: "IProjectRepository | None" = None
_project_source_repository_instance: "IProjectSourceRepository | None" = None
_task_repository_instance: "ITaskRepository | None" = None
_version_repository_instance: "IVersionRepository | None" = None
_settings_repository_instance: "ISettingsRepository | None" = None
_embedding_service_instance: "IEmbeddingService | None" = None

# Override instances for testing
_repository_override: "IPageRepository | None" = None
_source_repository_override: "ISourceRepository | None" = None
_code_example_repository_override: "ICodeExampleRepository | None" = None
_project_repository_override: "IProjectRepository | None" = None
_project_source_repository_override: "IProjectSourceRepository | None" = None
_task_repository_override: "ITaskRepository | None" = None
_version_repository_override: "IVersionRepository | None" = None
_settings_repository_override: "ISettingsRepository | None" = None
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
        from .infrastructure.postgres.page_repository import PostgresPageRepository

        _repository_instance = PostgresPageRepository()
    elif repo_type == "memory":
        from .infrastructure.memory.page_repository import InMemoryPageRepository

        _repository_instance = InMemoryPageRepository()
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _repository_instance


def get_source_repository() -> "ISourceRepository":
    """
    Get the source repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        ISourceRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _source_repository_instance

    # Check for test override first
    if _source_repository_override is not None:
        return _source_repository_override

    # Return cached instance if available
    if _source_repository_instance is not None:
        return _source_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.source_repository import SupabaseSourceRepository

        _source_repository_instance = SupabaseSourceRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.source_repository import PostgresSourceRepository

        _source_repository_instance = PostgresSourceRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemorySourceRepository
        raise NotImplementedError("InMemorySourceRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _source_repository_instance


def get_code_example_repository() -> "ICodeExampleRepository":
    """
    Get the code example repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        ICodeExampleRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _code_example_repository_instance

    # Check for test override first
    if _code_example_repository_override is not None:
        return _code_example_repository_override

    # Return cached instance if available
    if _code_example_repository_instance is not None:
        return _code_example_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.code_example_repository import SupabaseCodeExampleRepository

        _code_example_repository_instance = SupabaseCodeExampleRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.code_example_repository import PostgresCodeExampleRepository

        _code_example_repository_instance = PostgresCodeExampleRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemoryCodeExampleRepository
        raise NotImplementedError("InMemoryCodeExampleRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _code_example_repository_instance


def get_project_repository() -> "IProjectRepository":
    """
    Get the project repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        IProjectRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _project_repository_instance

    # Check for test override first
    if _project_repository_override is not None:
        return _project_repository_override

    # Return cached instance if available
    if _project_repository_instance is not None:
        return _project_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.project_repository import SupabaseProjectRepository

        _project_repository_instance = SupabaseProjectRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.project_repository import PostgresProjectRepository

        _project_repository_instance = PostgresProjectRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemoryProjectRepository
        raise NotImplementedError("InMemoryProjectRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _project_repository_instance


def get_project_source_repository() -> "IProjectSourceRepository":
    """
    Get the project source repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        IProjectSourceRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _project_source_repository_instance

    # Check for test override first
    if _project_source_repository_override is not None:
        return _project_source_repository_override

    # Return cached instance if available
    if _project_source_repository_instance is not None:
        return _project_source_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.project_source_repository import SupabaseProjectSourceRepository

        _project_source_repository_instance = SupabaseProjectSourceRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.project_source_repository import PostgresProjectSourceRepository

        _project_source_repository_instance = PostgresProjectSourceRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemoryProjectSourceRepository
        raise NotImplementedError("InMemoryProjectSourceRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _project_source_repository_instance


def get_task_repository() -> "ITaskRepository":
    """
    Get the task repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        ITaskRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _task_repository_instance

    # Check for test override first
    if _task_repository_override is not None:
        return _task_repository_override

    # Return cached instance if available
    if _task_repository_instance is not None:
        return _task_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.task_repository import SupabaseTaskRepository

        _task_repository_instance = SupabaseTaskRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.task_repository import PostgresTaskRepository

        _task_repository_instance = PostgresTaskRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemoryTaskRepository
        raise NotImplementedError("InMemoryTaskRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _task_repository_instance


def get_version_repository() -> "IVersionRepository":
    """
    Get the version repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        IVersionRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _version_repository_instance

    # Check for test override first
    if _version_repository_override is not None:
        return _version_repository_override

    # Return cached instance if available
    if _version_repository_instance is not None:
        return _version_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.version_repository import SupabaseVersionRepository

        _version_repository_instance = SupabaseVersionRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.version_repository import PostgresVersionRepository

        _version_repository_instance = PostgresVersionRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemoryVersionRepository
        raise NotImplementedError("InMemoryVersionRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _version_repository_instance


def get_settings_repository() -> "ISettingsRepository":
    """
    Get the settings repository instance.

    Creates a singleton instance based on REPOSITORY_TYPE.
    Test overrides take precedence.

    Returns:
        ISettingsRepository implementation

    Raises:
        ValueError: If unknown repository type
        ImportError: If required backend is not installed
    """
    global _settings_repository_instance

    # Check for test override first
    if _settings_repository_override is not None:
        return _settings_repository_override

    # Return cached instance if available
    if _settings_repository_instance is not None:
        return _settings_repository_instance

    # Create new instance based on type
    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.settings_repository import SupabaseSettingsRepository

        _settings_repository_instance = SupabaseSettingsRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.settings_repository import PostgresSettingsRepository

        _settings_repository_instance = PostgresSettingsRepository()
    elif repo_type == "memory":
        # TODO: Implement InMemorySettingsRepository
        raise NotImplementedError("InMemorySettingsRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _settings_repository_instance


# Prompt repository singleton
_prompt_repository_instance: "IPromptRepository | None" = None
_prompt_repository_override: "IPromptRepository | None" = None


def get_prompt_repository() -> "IPromptRepository":
    """
    Get the prompt repository instance based on REPOSITORY_TYPE.

    Creates a singleton instance. Test overrides take precedence.

    Returns:
        IPromptRepository implementation based on configuration
    """
    global _prompt_repository_instance

    # Check for test override first
    if _prompt_repository_override is not None:
        return _prompt_repository_override

    # Return cached instance if available
    if _prompt_repository_instance is not None:
        return _prompt_repository_instance

    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.prompt_repository import SupabasePromptRepository
        _prompt_repository_instance = SupabasePromptRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.prompt_repository import PostgresPromptRepository
        _prompt_repository_instance = PostgresPromptRepository()
    elif repo_type == "memory":
        raise NotImplementedError("InMemoryPromptRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _prompt_repository_instance


# Migration repository singleton
_migration_repository_instance: "IMigrationRepository | None" = None
_migration_repository_override: "IMigrationRepository | None" = None


def get_migration_repository() -> "IMigrationRepository":
    """
    Get the migration repository instance based on REPOSITORY_TYPE.

    Creates a singleton instance. Test overrides take precedence.

    Returns:
        IMigrationRepository implementation based on configuration
    """
    global _migration_repository_instance

    # Check for test override first
    if _migration_repository_override is not None:
        return _migration_repository_override

    # Return cached instance if available
    if _migration_repository_instance is not None:
        return _migration_repository_instance

    repo_type = get_repository_type()

    if repo_type == "supabase":
        from .infrastructure.supabase.migration_repository import SupabaseMigrationRepository
        _migration_repository_instance = SupabaseMigrationRepository()
    elif repo_type == "postgres":
        from .infrastructure.postgres.migration_repository import PostgresMigrationRepository
        _migration_repository_instance = PostgresMigrationRepository()
    elif repo_type == "memory":
        raise NotImplementedError("InMemoryMigrationRepository not yet implemented")
    else:
        raise ValueError(f"Unknown repository type: {repo_type}. Valid options: 'supabase', 'postgres', 'memory'")

    return _migration_repository_instance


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
    Override the page repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _repository_override
    _repository_override = repository


def override_project_repository(repository: "IProjectRepository") -> None:
    """
    Override the project repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _project_repository_override
    _project_repository_override = repository


def override_task_repository(repository: "ITaskRepository") -> None:
    """
    Override the task repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _task_repository_override
    _task_repository_override = repository


def override_project_source_repository(repository: "IProjectSourceRepository") -> None:
    """
    Override the project source repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _project_source_repository_override
    _project_source_repository_override = repository


def override_embedding_service(service: "IEmbeddingService") -> None:
    """
    Override the embedding service for testing.

    Args:
        service: Embedding service instance to use
    """
    global _embedding_service_override
    _embedding_service_override = service


def override_source_repository(repository: "ISourceRepository") -> None:
    """
    Override the source repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _source_repository_override
    _source_repository_override = repository


def override_code_example_repository(repository: "ICodeExampleRepository") -> None:
    """
    Override the code example repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _code_example_repository_override
    _code_example_repository_override = repository


def override_version_repository(repository: "IVersionRepository") -> None:
    """
    Override the version repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _version_repository_override
    _version_repository_override = repository


def override_settings_repository(repository: "ISettingsRepository") -> None:
    """
    Override the settings repository for testing.

    Args:
        repository: Repository instance to use
    """
    global _settings_repository_override
    _settings_repository_override = repository


def reset() -> None:
    """
    Reset all instances and overrides.

    Call this in test teardown to ensure clean state.
    Also clears REPOSITORY_TYPE env var to prevent test pollution.
    """
    global _repository_instance, _embedding_service_instance
    global _project_repository_instance, _project_source_repository_instance, _task_repository_instance
    global _source_repository_instance, _code_example_repository_instance
    global _version_repository_instance, _settings_repository_instance
    global _repository_override, _embedding_service_override
    global _project_repository_override, _project_source_repository_override, _task_repository_override
    global _source_repository_override, _code_example_repository_override
    global _version_repository_override, _settings_repository_override

    _repository_instance = None
    _project_repository_instance = None
    _project_source_repository_instance = None
    _task_repository_instance = None
    _source_repository_instance = None
    _code_example_repository_instance = None
    _version_repository_instance = None
    _settings_repository_instance = None
    _embedding_service_instance = None
    _repository_override = None
    _project_repository_override = None
    _project_source_repository_override = None
    _task_repository_override = None
    _source_repository_override = None
    _code_example_repository_override = None
    _version_repository_override = None
    _settings_repository_override = None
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
        global _project_repository_instance, _project_source_repository_instance, _task_repository_instance
        global _source_repository_instance, _code_example_repository_instance
        global _version_repository_instance, _settings_repository_instance
        _repository_instance = None
        _project_repository_instance = None
        _project_source_repository_instance = None
        _task_repository_instance = None
        _source_repository_instance = None
        _code_example_repository_instance = None
        _version_repository_instance = None
        _settings_repository_instance = None
        _embedding_service_instance = None
