"""
Domain interfaces - Abstract contracts.

These interfaces define the contracts that infrastructure
implementations must fulfill. They enable dependency inversion
and make the system testable and backend-agnostic.
"""

from .code_example_repository import ICodeExampleRepository
from .embedding_service import EmbeddingError, IEmbeddingService
from .migration_repository import IMigrationRepository
from .page_repository import IPageRepository
from .project_repository import IProjectRepository
from .project_source_repository import IProjectSourceRepository
from .prompt_repository import IPromptRepository
from .settings_repository import ISettingsRepository
from .source_repository import ISourceRepository
from .task_repository import ITaskRepository
from .version_repository import IVersionRepository

__all__ = [
    "ICodeExampleRepository",
    "IMigrationRepository",
    "IPageRepository",
    "IProjectRepository",
    "IProjectSourceRepository",
    "IPromptRepository",
    "ISettingsRepository",
    "ISourceRepository",
    "ITaskRepository",
    "IVersionRepository",
    "IEmbeddingService",
    "EmbeddingError",
]
