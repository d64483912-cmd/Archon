"""
PostgreSQL infrastructure implementation.

Uses asyncpg with pgvector extension for direct PostgreSQL access.
This is the target backend for self-hosted deployments.
"""

from .code_example_repository import PostgresCodeExampleRepository
from .page_repository import PostgresPageRepository
from .project_repository import PostgresProjectRepository
from .project_source_repository import PostgresProjectSourceRepository
from .settings_repository import PostgresSettingsRepository
from .source_repository import PostgresSourceRepository
from .task_repository import PostgresTaskRepository
from .version_repository import PostgresVersionRepository

__all__ = [
    "PostgresCodeExampleRepository",
    "PostgresPageRepository",
    "PostgresProjectRepository",
    "PostgresProjectSourceRepository",
    "PostgresSettingsRepository",
    "PostgresSourceRepository",
    "PostgresTaskRepository",
    "PostgresVersionRepository",
]
